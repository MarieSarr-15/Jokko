from django.conf import settings
from django.http import Http404
from django.shortcuts import render

from accounts.membres import membre

from . import services


def liste(request):
    return render(request, 'salons/liste.html', {
        'salons': services.liste(),
        'restants': services.restants(request.user),
        'par_jour': settings.SALON_MESSAGES_JOUR,
    })


def salon(request, code):
    if code not in services.SALONS:
        raise Http404
    return render(request, 'salons/salon.html', {
        'salon': services.salon(code), 'connecte': bool(membre(request.user)),
        'longueur': services.LONGUEUR,
    })
