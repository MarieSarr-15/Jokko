"""Vues signalement et blocage."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from chat.models import Discussion
from chat.services import terminer

from accounts.membres import Refus

from . import services
from .models import Blocage, Signalement


def _retour_signalements(request, vue='signales'):
    messages.success(request, 'C’est fait.')
    reponse = redirect('payments:tableau')
    reponse['Location'] += f'?vue={vue}'
    return reponse


@login_required
@require_POST
def decider(request, pk):
    """L'admin règle un signalement."""
    if not request.user.is_superuser:
        raise Http404
    choix = request.POST.get('choix')
    if choix not in ('supprimer', 'bloquer', 'ignorer'):
        return HttpResponse(status=400)
    services.decider(pk, choix)
    return _retour_signalements(request)


@require_POST
def suggerer(request):
    """Suggestion écrite sur l'accueil, sans compte."""
    try:
        services.suggerer(request.guest_id, request.POST.get('contenu'))
    except Refus as refus:
        messages.warning(request, refus.message)
    else:
        messages.success(request, '💡 Merci ! Ta suggestion est bien arrivée.')
    return redirect('home')


@login_required
@require_POST
def suggestion_lue(request, pk):
    if not request.user.is_superuser:
        raise Http404
    services.suggestion_lue(pk)
    return _retour_signalements(request, 'suggestions')


@login_required
@require_POST
def debloquer(request, pk):
    if not request.user.is_superuser:
        raise Http404
    services.debloquer(pk)
    return _retour_signalements(request)


@require_POST
def signaler(request, discussion_id):
    discussion = get_object_or_404(Discussion, pk=discussion_id)
    user = request.user if request.user.is_authenticated else None
    guest_id = request.guest_id
    if not discussion.est_participant(user=user, guest_id=guest_id):
        messages.error(request, 'Action non autorisée.')
        return redirect('home')

    autre_user, autre_guest = discussion.get_autre(user=user, guest_id=guest_id)
    Signalement.objects.create(
        signaleur_user=user if user and user.is_authenticated else None,
        signaleur_guest='' if user and user.is_authenticated else guest_id,
        signale_user=autre_user,
        signale_guest=autre_guest or '',
        discussion=discussion,
        motif=request.POST.get('motif', 'autre'),
        description=request.POST.get('description', '')[:1000],
    )
    messages.success(request, 'Signalement envoyé. Merci.')
    return redirect('chat:salle', discussion_id=discussion.pk)


@require_POST
def bloquer(request, discussion_id):
    discussion = get_object_or_404(Discussion, pk=discussion_id)
    user = request.user if request.user.is_authenticated else None
    guest_id = request.guest_id
    if not discussion.est_participant(user=user, guest_id=guest_id):
        return redirect('home')

    autre_user, autre_guest = discussion.get_autre(user=user, guest_id=guest_id)
    Blocage.objects.get_or_create(
        bloqueur_user=user if user and user.is_authenticated else None,
        bloqueur_guest='' if user and user.is_authenticated else guest_id,
        bloque_user=autre_user,
        bloque_guest=autre_guest or '',
    )
    terminer(discussion)
    messages.info(request, 'Utilisateur bloqué. Discussion terminée.')
    return redirect('home')
