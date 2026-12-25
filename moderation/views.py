"""Vues signalement et blocage."""
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from chat.models import Discussion
from chat.services import terminer

from .models import Blocage, Signalement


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
