"""Paiement Premium : Wave, encaissé par SasPay."""
import logging
import re
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone

from subscriptions.models import Abonnement

from . import saspay
from .models import Paiement

log = logging.getLogger(__name__)


def numero_wave(texte):
    """« 77 123 45 67 » → « +221771234567 », ou None si le numéro est faux."""
    chiffres = re.sub(r'[\s.\-()]', '', texte or '')
    m = re.fullmatch(r'(?:\+221|00221|221)?(7[0-9]{8})', chiffres)
    return f'+221{m.group(1)}' if m else None


class PaiementService:

    @staticmethod
    def trop_d_essais(utilisateur):
        limite = timezone.now() - timedelta(minutes=10)
        return Paiement.objects.filter(utilisateur=utilisateur, cree_le__gte=limite).count() >= 5

    @staticmethod
    def initier(utilisateur, telephone, url_retour):
        """Crée le paiement chez SasPay. `url_retour(reference)` donne l'adresse de retour."""
        paiement = Paiement.objects.create(
            utilisateur=utilisateur,
            montant=settings.PREMIUM_OFFRES['mois']['prix'],
            methode='wave',
            metadata={'mode': 'test' if saspay.est_test() else 'live'},
        )
        try:
            identifiant, url = saspay.creer_paiement(
                paiement, telephone, url_retour(paiement.reference))
        except saspay.SaspayErreur as e:
            log.error('SasPay a refusé %s (HTTP %s) : %s', paiement.reference, e.statut, e)
            paiement.statut = 'echoue'
            paiement.save(update_fields=['statut'])
            raise
        paiement.transaction_id = identifiant
        paiement.metadata['checkout_url'] = url
        paiement.save(update_fields=['transaction_id', 'metadata'])
        return paiement

    @staticmethod
    def verifier(paiement):
        """Demande l'état réel à SasPay et active Premium seulement si c'est payé."""
        if paiement.statut != 'en_attente' or not paiement.transaction_id:
            return paiement
        data = saspay.verifier_paiement(paiement.transaction_id)
        statut = data.get('status')
        if statut == 'SUCCESS':
            try:
                montant = Decimal(str(data.get('requested_amount')))
            except InvalidOperation:
                montant = Decimal(0)
            if (not montant.is_finite() or montant < paiement.montant
                    or data.get('currency') != 'XOF'):
                log.error('Montant inattendu pour %s', paiement.reference)
                return paiement
            return PaiementService.confirmer(paiement)
        if statut in ('FAILED', 'CANCELLED'):
            log.error('Paiement %s refusé : %s', paiement.reference, data.get('failure_reason'))
            Paiement.objects.filter(pk=paiement.pk, statut='en_attente').update(statut='echoue')
            paiement.refresh_from_db()
        return paiement

    @staticmethod
    def rattraper(utilisateur):
        """Le client a payé mais n'est pas revenu par le lien : on revérifie."""
        attente = Paiement.objects.filter(
            utilisateur=utilisateur, statut='en_attente',
            cree_le__gte=timezone.now() - timedelta(days=3),
        ).exclude(transaction_id='')[:3]
        if not attente or not cache.add(f'rattrapage-{utilisateur.pk}', 1, 15):
            return False
        active = False
        for paiement in attente:
            try:
                active |= PaiementService.verifier(paiement).statut == 'confirme'
            except saspay.SaspayErreur as e:
                log.warning('Vérification impossible %s : %s', paiement.reference, e)
                break
        return active

    @staticmethod
    def confirmer(paiement):
        """Active Premium une seule fois ; le temps restant est gardé."""
        with transaction.atomic():
            paiement = Paiement.objects.select_for_update().get(pk=paiement.pk)
            if paiement.statut == 'confirme':
                return paiement
            now = timezone.now()
            anciens = Abonnement.objects.select_for_update().filter(
                utilisateur=paiement.utilisateur, est_actif=True)
            depart = max([now, *(a.date_fin for a in anciens)])
            anciens.update(est_actif=False)
            paiement.abonnement = Abonnement.objects.create(
                utilisateur=paiement.utilisateur,
                date_debut=now,
                date_fin=depart + timedelta(days=paiement.offre['jours']),
                montant=paiement.montant,
            )
            paiement.statut = 'confirme'
            paiement.confirme_le = now
            paiement.save()
        return paiement
