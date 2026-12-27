from django.conf import settings
from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render

from accounts.membres import membre

from . import services


def liste(request):
    return render(request, 'salons/liste.html', {
        'salons': [services.salon(code) for code in services.SALONS],
        'restants': services.restants(request.user),
        'par_jour': settings.SALON_MESSAGES_JOUR,
    })


def salon(request, code):
    if code not in services.SALONS:
        raise Http404
    if not services.peut_entrer(code, request.user):
        messages.info(request, f'Le salon {services.SALONS[code][1]} est réservé aux abonnés.')
        return redirect('subscriptions:premium')
    return render(request, 'salons/salon.html', {
        'salon': services.salon(code), 'connecte': bool(membre(request.user)),
        'longueur': services.LONGUEUR,
    })
