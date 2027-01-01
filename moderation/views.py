"""Vues signalement et blocage."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from chat.models import Discussion

from accounts.membres import Refus, membre
from accounts.services import compte_du_telephone

from . import services


def _retour(request, vue, texte='C’est fait.'):
    if texte:
        messages.success(request, texte)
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
    return _retour(request, 'signales')


@require_POST
def suggerer(request):
    """Suggestion écrite sur l'accueil, sans compte."""
    try:
        suggestion = services.suggerer(request.guest_id, request.POST.get('contenu'))
    except Refus as refus:
        messages.warning(request, refus.message)
    else:
        # Son pseudo permet de lui rendre la réponse, même dans plusieurs semaines
        suggestion.utilisateur_id = compte_du_telephone(request).pk
        suggestion.save(update_fields=['utilisateur'])
        messages.success(request, '💡 Merci ! Ta suggestion est bien arrivée. Si on te répond, tu le verras en haut du site.')
    return redirect('home')


@never_cache
def reponses(request):
    """Mes suggestions et les réponses reçues."""
    miennes = services.mes_suggestions(request.user, request.guest_id)
    liste = list(miennes[:20])
    miennes.exclude(reponse='').update(reponse_vue=True)
    return render(request, 'moderation/reponses.html', {'suggestions': liste})


@login_required
@require_POST
def repondre_suggestion(request, pk):
    if not request.user.is_superuser:
        raise Http404
    try:
        services.repondre_suggestion(pk, request.POST.get('reponse'))
    except Refus as refus:
        messages.warning(request, refus.message)
        return _retour(request, 'suggestions', None)
    return _retour(request, 'suggestions', 'Réponse envoyée.')


@login_required
@require_POST
def suggestion_lue(request, pk):
    if not request.user.is_superuser:
        raise Http404
    services.suggestion_lue(pk)
    return _retour(request, 'suggestions')


@login_required
@require_POST
def debloquer(request, pk):
    if not request.user.is_superuser:
        raise Http404
    services.debloquer(pk)
    return _retour(request, 'signales')


@login_required
@require_POST
def debloquer_sans_compte(request, pk):
    if not request.user.is_superuser:
        raise Http404
    services.debloquer_sans_compte(pk)
    return _retour(request, 'signales')


@require_POST
def signaler(request, discussion_id):
    """Signale l'inconnu : la discussion s'arrête et les deux ne se retrouvent plus."""
    discussion = get_object_or_404(Discussion, pk=discussion_id)
    user = membre(request.user)
    if not discussion.est_participant(user=user, guest_id=request.guest_id):
        raise Http404
    services.signaler_discussion(discussion, user, request.guest_id, request.POST.get('motif'))
    messages.success(request, 'Merci, c’est signalé. Vous ne vous retrouverez plus.')
    return redirect('home')
