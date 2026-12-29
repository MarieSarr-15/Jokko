"""Paiement par le lien Wave Business : la personne qui gère Jokkoo valide à la main."""
from django.conf import settings
from django.db import transaction
from django.db.models import Exists, OuterRef, Sum
from django.utils import timezone

from accounts.models import Utilisateur
from subscriptions.models import Abonnement

from .models import Paiement
from .services import PaiementService


def lien_wave(montant):
    return f'{settings.WAVE_LIEN}?amount={montant}'


def demandes():
    return Paiement.objects.filter(metadata__mode='manuel', utilisateur__is_superuser=False)


def tableau():
    """Chiffres et listes du tableau de bord."""
    attente = list(demandes().filter(statut='en_attente').select_related('utilisateur').order_by('cree_le'))
    attente.sort(key=lambda p: not p.metadata.get('dit_paye'))
    abonnes = Abonnement.objects.filter(
        est_actif=True, date_fin__gte=timezone.now(), utilisateur__is_superuser=False).select_related('utilisateur').order_by('date_fin')
    debut_mois = timezone.localtime().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    recu = Paiement.objects.filter(
        metadata__mode__in=('manuel', 'live'), statut='confirme', confirme_le__gte=debut_mois,
        utilisateur__is_superuser=False,
    ).aggregate(total=Sum('montant'))['total'] or 0
    membres = Utilisateur.objects.filter(is_guest=False, is_active=True, is_superuser=False)
    return {
        'attente': attente,
        'abonnes': abonnes[:200],
        'nb_abonnes': abonnes.values('utilisateur').distinct().count(),
        'recu': recu,
        'membres': membres.count(),
        'membres_mail': membres.filter(sans_mail=False).count(),
        'liste_membres': membres.annotate(premium=Exists(
            Abonnement.objects.filter(utilisateur=OuterRef('pk'), est_actif=True, date_fin__gte=timezone.now()),
        )).order_by('sans_mail', '-date_inscription')[:300],
        'derniers': demandes().filter(
            statut__in=('confirme', 'echoue')).select_related('utilisateur').order_by('-cree_le')[:20],
    }


def derniere(utilisateur):
    return demandes().filter(utilisateur=utilisateur).order_by('-cree_le').first()


def declarer(utilisateur, telephone, offre=None):
    """Le client donne son numéro et ouvre Wave : une seule demande en attente par personne (le numéro et l'offre peuvent être corrigés)."""
    with transaction.atomic():
        Utilisateur.objects.select_for_update().get(pk=utilisateur.pk)
        paiement = demandes().filter(utilisateur=utilisateur, statut='en_attente').first()
        if paiement is None:
            paiement = Paiement(utilisateur=utilisateur, methode='wave')
            offre = offre if offre in settings.PREMIUM_OFFRES else 'mois'
        paiement.metadata = {**paiement.metadata, 'mode': 'manuel', 'telephone': telephone}
        # Une fois payé, l'offre ne change plus
        if offre in settings.PREMIUM_OFFRES and not paiement.metadata.get('dit_paye'):
            paiement.metadata['offre'] = offre
            paiement.montant = settings.PREMIUM_OFFRES[offre]['prix']
        paiement.save()
    return paiement


def jai_paye(utilisateur):
    """« J'ai payé » : simple information, rien n'est activé."""
    with transaction.atomic():
        paiement = demandes().select_for_update().filter(
            utilisateur=utilisateur, statut='en_attente').first()
        if paiement:
            paiement.metadata['dit_paye'] = True
            paiement.save(update_fields=['metadata'])
    return paiement


def decider(reference, accepter):
    """Accepte ou refuse une demande. None si elle a déjà été traitée."""
    with transaction.atomic():
        paiement = demandes().select_for_update().filter(
            reference=reference, statut='en_attente').first()
        if paiement is None:
            return None
        if accepter:
            return PaiementService.confirmer(paiement)
        paiement.statut = 'echoue'
        paiement.save(update_fields=['statut'])
        return paiement
