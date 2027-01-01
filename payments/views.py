"""Vues du paiement Wave (via SasPay)."""
import hashlib
import hmac
import json
import logging
import time
from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from accounts import presence

from moderation import services as moderation

from . import manuel, saspay
from .models import Paiement
from .services import PaiementService, numero_wave

log = logging.getLogger(__name__)
MERCI = 'Paiement reçu ! Ton Premium est actif 🎉'


@login_required
@require_POST
def initier(request):
    def refus(texte):
        messages.error(request, texte)
        return redirect('subscriptions:premium')

    if settings.PAIEMENT_MANUEL or not saspay.disponible():
        return refus('Le paiement n’est pas encore disponible.')
    # Un ancien paiement a peut-être abouti : ne pas faire payer deux fois.
    if PaiementService.rattraper(request.user):
        messages.success(request, MERCI)
        return redirect('accounts:profil')
    if request.user.est_premium:
        return redirect('accounts:profil')
    if not request.user.email:
        return refus('Il faut un compte avec un email pour payer.')
    telephone = numero_wave(request.POST.get('telephone'))
    if not telephone:
        return refus('Numéro Wave incorrect. Exemple : 77 123 45 67.')
    if PaiementService.trop_d_essais(request.user):
        return refus('Trop d’essais. Réessaie dans 10 minutes.')

    try:
        paiement = PaiementService.initier(
            request.user, telephone,
            lambda ref: request.build_absolute_uri(reverse('payments:retour', args=[ref])))
    except saspay.SaspayErreur:
        return refus('Wave ne répond pas pour le moment. Tu n’as rien payé, réessaie bientôt.')
    return redirect(paiement.metadata['checkout_url'] or reverse('payments:retour', args=[paiement.reference]))


@login_required
@require_POST
def declarer(request):
    """Le client donne son numéro, puis Wave s'ouvre : rien n'est activé ici."""
    fenetre = request.headers.get('X-Requested-With') == 'fetch'
    if not settings.PAIEMENT_MANUEL or request.user.est_premium:
        return HttpResponse(status=409) if fenetre else redirect('subscriptions:premium')
    telephone = numero_wave(request.POST.get('telephone'))
    if not telephone:
        if fenetre:
            return HttpResponse(status=400)
        messages.error(request, 'Numéro Wave incorrect. Exemple : 77 123 45 67.')
        return redirect('subscriptions:premium')
    if request.user.sans_mail:
        return HttpResponse(status=409) if fenetre else redirect('subscriptions:premium')
    paiement = manuel.declarer(request.user, telephone, request.POST.get('offre'))
    if fenetre:
        return HttpResponse(status=204)
    if request.POST.get('corriger'):
        messages.success(request, 'C’est corrigé.')
        return redirect('subscriptions:premium')
    return redirect(manuel.lien_wave(paiement.montant))


@login_required
@require_POST
def jai_paye(request):
    manuel.jai_paye(request.user)
    return redirect('subscriptions:premium')


@never_cache
@login_required
def etat(request):
    """La page du client demande si son paiement a été accepté."""
    demande = manuel.derniere(request.user)
    return JsonResponse({'statut': demande.statut if demande else ''})


def _reserve_admin(request):
    if not request.user.is_superuser:
        raise Http404


@never_cache
@login_required
def tableau(request):
    _reserve_admin(request)
    page = 'payments/_tableau.html' if 'partiel' in request.GET else 'payments/tableau.html'
    vue = request.GET.get('vue')
    if vue not in ('en_ligne', 'abonnes', 'paiements', 'membres', 'signales', 'suggestions'):
        vue = 'valider'
    return render(request, page, {
        **manuel.tableau(), 'en_ligne': presence.compter(), 'vue': vue,
        'signales': moderation.a_traiter(), 'bloques': moderation.bloques(),
        'bloques_sans_compte': moderation.bloques_sans_compte(),
        'suggestions': moderation.suggestions(), 'nouvelles': moderation.nouvelles_suggestions()})


@login_required
@require_POST
def decider(request, reference):
    _reserve_admin(request)
    choix = request.POST.get('choix')
    if choix not in ('accepter', 'refuser'):
        return HttpResponse(status=400)
    paiement = manuel.decider(reference, accepter=choix == 'accepter')
    if paiement is None:
        messages.info(request, 'Cette demande a déjà été traitée.')
    elif choix == 'accepter':
        messages.success(request, f'Premium de {paiement.offre["nom"]} activé pour {paiement.utilisateur.pseudonyme} 🎉')
    else:
        messages.info(request, f'Demande de {paiement.utilisateur.pseudonyme} refusée.')
    return redirect('payments:tableau')


@login_required
def retour(request, reference):
    """Retour de Wave : on ne croit que la réponse de SasPay."""
    paiement = get_object_or_404(Paiement, reference=reference, utilisateur=request.user)
    try:
        paiement = PaiementService.verifier(paiement)
    except saspay.SaspayErreur as e:
        log.warning('Vérification impossible %s : %s', reference, e)
    if paiement.statut == 'confirme':
        messages.success(request, MERCI)
        return redirect('accounts:profil')
    if paiement.statut != 'en_attente':
        messages.error(request, 'Wave a refusé le paiement. Tu n’as rien payé, tu peux réessayer.')
        return redirect('subscriptions:premium')
    return render(request, 'payments/attente.html', {
        'paiement': paiement,
        'checkout_url': paiement.metadata.get('checkout_url', ''),
        'actualiser': paiement.cree_le > timezone.now() - timedelta(minutes=15),
    })


@csrf_exempt
@require_POST
def webhook_saspay(request):
    """SasPay prévient qu'un paiement a changé : on vérifie la signature, puis l'état réel."""
    secret = settings.SASPAY_WEBHOOK_SECRET
    if not secret:
        return HttpResponse(status=503)
    horodatage = request.headers.get('X-Webhook-Timestamp', '')
    signature = request.headers.get('X-Webhook-Signature', '')
    try:
        recent = abs(time.time() - int(horodatage)) <= 300
    except ValueError:
        recent = False
    attendue = hmac.new(
        secret.encode(), horodatage.encode() + b'.' + request.body, hashlib.sha256).hexdigest()
    if not recent or not hmac.compare_digest(attendue.encode(), signature.encode()):
        return HttpResponse(status=403)
    try:
        identifiant = json.loads(request.body)['data']['id']
    except (ValueError, KeyError, TypeError):
        return HttpResponse(status=400)
    paiement = Paiement.objects.filter(transaction_id=str(identifiant)).first() if identifiant else None
    if paiement:
        try:
            PaiementService.verifier(paiement)
        except saspay.SaspayErreur:
            return HttpResponse(status=503)  # SasPay réessaiera
    return HttpResponse(status=200)
