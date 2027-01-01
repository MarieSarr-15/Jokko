"""Vues matching global et par localité."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from moderation.services import ecarte

from .models import Localite, Region, Ville
from .services import annuler_file, derniere_file, rejoindre_file


def _bloque(request):
    messages.warning(request, 'Tu es bloqué : tu ne peux plus discuter sur Jokkoo.')
    return redirect('home')


def chercher_inconnu(request):
    """Matching global (gratuit, invités OK)."""
    if ecarte(request.user, request.guest_id):
        return _bloque(request)
    discussion, file_attente = rejoindre_file(
        request.user if request.user.is_authenticated else None,
        request.guest_id,
        localite=None,
    )
    if discussion:
        return redirect('chat:salle', discussion_id=discussion.pk)
    return render(request, 'matching/attente.html', {
        'file': file_attente,
        'mode': 'global',
        'titre': 'Recherche d\'un inconnu…',
    })


@require_POST
def annuler_recherche(request):
    annuler_file(
        request.user if request.user.is_authenticated else None,
        request.guest_id,
    )
    messages.info(request, 'Recherche annulée.')
    return redirect('home')


def statut_recherche(request):
    """API polling : statut de la file d'attente."""
    derniere = derniere_file(
        request.user if request.user.is_authenticated else None,
        request.guest_id,
    )
    if derniere and derniere.statut == 'en_attente':
        return JsonResponse({'statut': 'en_attente'})
    if derniere and derniere.statut == 'matched':
        if derniere.discussion and derniere.discussion.statut == 'active':
            return JsonResponse({'statut': 'matched', 'discussion_id': derniere.discussion_id})
        # L'autre est parti avant notre arrivée : il faut relancer une recherche
        return JsonResponse({'statut': 'relancer'})
    return JsonResponse({'statut': 'aucune'})


@login_required
def rencontres_localite(request):
    """Premium exclusive : choisir une localité."""
    if not request.user.est_premium:
        messages.warning(request, 'Les rencontres par localité sont réservées aux membres Premium.')
        return redirect('subscriptions:premium')
    regions = Region.objects.prefetch_related('villes__localites').all()
    return render(request, 'matching/localites.html', {'regions': regions})


@login_required
def chercher_par_localite(request, localite_id):
    if not request.user.est_premium:
        messages.warning(request, 'Fonctionnalité Premium uniquement.')
        return redirect('subscriptions:premium')
    if ecarte(request.user, request.guest_id):
        return _bloque(request)
    localite = get_object_or_404(Localite, pk=localite_id)
    discussion, file_attente = rejoindre_file(request.user, request.guest_id, localite=localite)
    if discussion:
        return redirect('chat:salle', discussion_id=discussion.pk)
    return render(request, 'matching/attente.html', {
        'file': file_attente,
        'mode': 'localite',
        'localite': localite,
        'titre': f'Recherche près de {localite.nom}…',
    })


def api_villes(request, region_id):
    villes = Ville.objects.filter(region_id=region_id).values('id', 'nom')
    return JsonResponse({'villes': list(villes)})


def api_localites(request, ville_id):
    localites = Localite.objects.filter(ville_id=ville_id).values('id', 'nom')
    return JsonResponse({'localites': list(localites)})
