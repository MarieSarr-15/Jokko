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
    demande = manuel.derniere(request.user) if request.user.is_authenticated else None
    abo = (request.user.abonnements.filter(est_actif=True).order_by('-date_fin').first()
           if request.user.is_authenticated else None)
    return render(request, 'subscriptions/premium.html', {
        'offres': [{**offre, 'code': code, 'lien': manuel.lien_wave(offre['prix'])}
                   for code, offre in settings.PREMIUM_OFFRES.items()],
        'prix': settings.PREMIUM_OFFRES['mois']['prix'],
        'manuel': settings.PAIEMENT_MANUEL,
        'demande': demande,
        'lien_wave': manuel.lien_wave(demande.montant) if demande else '',
        'abo': abo,
        'choix_plus_bas': (settings.PAIEMENT_MANUEL and request.user.is_authenticated and not request.user.sans_mail
                           and not (demande and demande.statut == 'en_attente')),
        'paiement_ok': saspay.disponible(),
    })
