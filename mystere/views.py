from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from accounts.membres import Refus, membre
from accounts.services import compte_du_telephone
from moderation.services import signaler_mystere

from . import services


@never_cache
def page(request):
    contexte = {'par_jour': settings.MYSTERES_JOUR, 'longueur': services.LONGUEUR,
                'restants': services.restants(request.user)}
    if membre(request.user):
        contexte.update(recu=services.message_recu(request.user), echanges=services.echanges(request.user))
        contexte['version'] = services.etat(request.user)['version']
        services.tout_vu(request.user)
    else:
        contexte['attend'] = services.un_message_attend()
    return render(request, 'mystere/page.html', contexte)


@never_cache
def etat(request):
    if not membre(request.user):
        return JsonResponse({'texte': '', 'version': ''})
    return JsonResponse(services.etat(request.user))


def _refuse(request, refus):
    messages.warning(request, refus.message)
    return redirect('subscriptions:premium' if refus.premium else 'mystere:page')


@require_POST
def envoyer(request):
    try:
        services.envoyer(compte_du_telephone(request), request.POST.get('contenu'))
    except Refus as refus:
        return _refuse(request, refus)
    messages.success(request, '💌 C’est parti ! Ton message voyage vers un inconnu.')
    return redirect('mystere:page')


@login_required
@require_POST
def agir(request, pk, action):
    user = request.user
    try:
        if action == 'repondre':
            services.repondre(user, pk, request.POST.get('contenu'))
            messages.success(request, 'Réponse envoyée ! Tu peux aussi lui proposer de discuter.')
        elif action == 'passer':
            services.passer(user, pk)
        elif action == 'refuser':
            services.refuser(user, pk)
        elif action == 'signaler':
            signaler_mystere(user, pk, request.POST.get('motif'))
            messages.success(request, 'Merci, c’est signalé. Vous ne vous retrouverez plus.')
        elif action == 'discuter':
            discussion = services.accepter(user, pk)
            if discussion and discussion.statut == 'active':
                return redirect('chat:salle', discussion_id=discussion.pk)
        else:
            raise Http404
    except Refus as refus:
        return _refuse(request, refus)
    return redirect('mystere:page')
