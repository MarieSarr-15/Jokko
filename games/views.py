"""Catalogue des jeux et parties en solo."""
import json

from django.contrib import messages
from django.contrib.auth.views import redirect_to_login
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from . import moteur, services
from .models import Jeu


def liste_jeux(request):
    jeux = Jeu.objects.filter(est_actif=True).exclude(moteur='')
    return render(request, 'games/liste.html', {
        'jeux_duo': [j for j in jeux if j.mode == 'duo'],
        'jeux_solo': [j for j in jeux if j.mode == 'solo'],
        'restantes': services.parties_restantes(request.user),
    })


@require_POST
def commencer_solo(request, slug):
    jeu = get_object_or_404(Jeu.objects.exclude(moteur=''), slug=slug, est_actif=True, mode='solo')
    try:
        partie = services.commencer_solo(
            jeu, request.user, request.guest_id, request.POST.get('niveau', 'facile'))
    except services.JeuRefuse as refus:
        if refus.connexion:
            return redirect_to_login(reverse('games:liste'))
        messages.warning(request, refus.message)
        return redirect('subscriptions:premium' if refus.premium else 'games:liste')
    return redirect('games:partie_solo', partie_id=partie.pk)


def _vue_solo(partie):
    return {
        'restantes': services.parties_restantes(partie.joueur_user) if partie.statut == 'terminee' else None,
        'id': partie.pk, 'statut': partie.statut, 'etat': moteur.vue(partie.donnees, '1'),
        'jeu': {'id': partie.jeu_id, 'nom': partie.jeu.nom, 'icone': partie.jeu.icone},
    }


def partie_solo(request, partie_id):
    partie = get_object_or_404(
        services.parties_solo(request.user, request.guest_id).select_related('jeu'), pk=partie_id)
    return render(request, 'games/partie.html', {'partie': partie, 'vue': _vue_solo(partie)})


@require_POST
def coup_solo(request, partie_id):
    try:
        coup = json.loads(request.body)
    except ValueError:
        return JsonResponse({'erreur': 'Requête invalide'}, status=400)
    partie = services.jouer_solo(partie_id, request.user, request.guest_id, coup)
    if not partie:
        return JsonResponse({'erreur': 'Partie introuvable'}, status=404)
    return JsonResponse(_vue_solo(partie))
