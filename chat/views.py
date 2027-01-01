"""Vues chat."""
import uuid
from datetime import timedelta

from django.contrib import messages
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from games.models import Jeu

from amis import notifs
from amis.services import lien, marquer_vu, reponse_vue
from games.services import role_dans
from moderation.services import ecarte

from . import cadeaux, services
from .models import Discussion, Message

DERNIERS = 200   # messages affichés d'un coup ; le reste sur demande


def _user(request):
    return request.user if request.user.is_authenticated else None


def salle(request, discussion_id):
    """Salle de discussion temps réel."""
    discussion = get_object_or_404(Discussion, pk=discussion_id)
    user, guest_id = _user(request), request.guest_id

    if not discussion.est_participant(user=user, guest_id=guest_id):
        messages.error(request, 'Tu n\'as pas accès à cette discussion.')
        return redirect('home')
    if discussion.statut != 'active':
        messages.info(request, 'Cette discussion est terminée.')
        return redirect('home')

    ami = discussion.type_match == 'ami'
    if ami:
        marquer_vu(discussion.pk, role_dans(discussion, user, guest_id))
        reponse_vue(user, discussion=discussion)
    tous = discussion.messages.filter(est_supprime=False).select_related('auteur_user').order_by('-pk')
    liste = list(tous if 'tout' in request.GET else tous[:DERNIERS + 1])
    plus_anciens = 'tout' not in request.GET and len(liste) > DERNIERS
    liste = liste[:DERNIERS if plus_anciens else None][::-1]
    lien_ami = lien(discussion, user, guest_id)
    return render(request, 'chat/salle.html', {
        'discussion': discussion,
        'ami': ami,
        'lien_ami': lien_ami,
        'nom': lien_ami['pseudo'] if ami else 'Inconnu',
        'plus_anciens': plus_anciens,
        'messages_list': liste,
        'dernier_id': max((m.pk for m in liste), default=0),
        'jeux': Jeu.objects.filter(est_actif=True, mode='duo').exclude(moteur=''),
        'cadeaux': cadeaux.LISTE,
        'mon_guest': guest_id,
        'mon_user_id': user.id if user else None,
    })


def suivant(request, discussion_id):
    """Quitte la discussion et relance une recherche automatique."""
    discussion = get_object_or_404(Discussion, pk=discussion_id)
    if not discussion.est_participant(user=_user(request), guest_id=request.guest_id):
        return redirect('home')
    if discussion.type_match != 'ami':   # entre amis, partir ne ferme rien
        services.terminer(discussion)
    return redirect('matching:chercher')


def quitter(request, discussion_id):
    discussion = get_object_or_404(Discussion, pk=discussion_id)
    if not discussion.est_participant(user=_user(request), guest_id=request.guest_id):
        return redirect('home')
    if discussion.type_match == 'ami':
        return redirect('amis:liste')
    services.terminer(discussion, 'Un participant a quitté la discussion.')
    return redirect('home')


@require_POST
def envoyer_audio(request, discussion_id):
    discussion = get_object_or_404(Discussion, pk=discussion_id)
    user, guest_id = _user(request), request.guest_id
    if not discussion.est_participant(user=user, guest_id=guest_id):
        raise Http404
    if discussion.statut != 'active':
        return JsonResponse({'erreur': 'Cette discussion est terminée.'}, status=409)
    if ecarte(user, guest_id):
        return JsonResponse({'erreur': 'Tu es bloqué : tu ne peux plus écrire.'}, status=403)
    fichier = request.FILES.get('audio')
    if not fichier or fichier.size > services.AUDIO_TAILLE_MAX:
        return JsonResponse({'erreur': 'Audio absent ou trop long.'}, status=400)
    mime = services.type_audio(fichier.read(16))
    fichier.seek(0)
    if not mime:
        return JsonResponse({'erreur': 'Format audio non accepté.'}, status=400)

    msg = Message(
        discussion=discussion, type='audio', contenu='Message audio',
        auteur_user=user, auteur_guest='' if user else guest_id,
    )
    msg.audio.save(f'{uuid.uuid4().hex}.{mime.split("/")[1]}', fichier)
    if discussion.type_match == 'ami':
        notifs.nouveau_message(discussion, user)
        services.effacer_audios(discussion.messages.filter(
            cree_le__lt=timezone.now() - timedelta(days=services.AUDIO_AMIS_JOURS)))
    services.diffuser(discussion.pk, {'type': 'chat_message', 'message': services.message_json(msg)})
    return JsonResponse({'ok': True})


def ecouter_audio(request, message_id):
    """Sert un audio aux deux participants seulement."""
    msg = get_object_or_404(
        Message.objects.select_related('discussion').exclude(audio=''),
        pk=message_id, est_supprime=False)
    if not msg.discussion.est_participant(user=_user(request), guest_id=request.guest_id):
        raise Http404
    try:
        fichier = msg.audio.open('rb')
    except FileNotFoundError:
        raise Http404 from None
    reponse = FileResponse(fichier, content_type=f'audio/{msg.audio.name.rsplit(".", 1)[-1]}')
    reponse['Cache-Control'] = 'private, no-store'
    return reponse
