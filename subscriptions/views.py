"""Vues abonnement Premium."""
from django.conf import settings
from django.contrib import messages
from django.shortcuts import redirect, render

from payments import manuel, saspay
from payments.services import PaiementService


def premium(request):
    if request.user.is_superuser:
        return redirect('payments:tableau')
    if request.user.is_authenticated and PaiementService.rattraper(request.user):
        messages.success(request, 'Paiement reçu ! Ton Premium est actif 🎉')
        return redirect('accounts:profil')
    return render(request, 'subscriptions/premium.html', {
        'prix': settings.PREMIUM_PRIX_FCFA,
        'duree': settings.PREMIUM_DUREE_JOURS,
        'manuel': settings.PAIEMENT_MANUEL,
        'lien_wave': manuel.lien_wave(),
        'demande': manuel.derniere(request.user) if request.user.is_authenticated else None,
        'paiement_ok': saspay.disponible(),
    })
