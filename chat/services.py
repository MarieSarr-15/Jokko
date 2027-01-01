"""Messages audio et fin de discussion."""
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.utils import timezone

from .models import Discussion, Message

AUDIO_TAILLE_MAX = 2 * 1024 * 1024
AUDIO_AMIS_JOURS = 30   # entre amis les audios sont gardés un mois, pour ne pas remplir le disque


def type_audio(debut):
    """Type réel du fichier d'après ses premiers octets, None si ce n'est pas un audio accepté."""
    if debut.startswith(b'\x1aE\xdf\xa3'):
        return 'audio/webm'
    if debut.startswith(b'OggS'):
        return 'audio/ogg'
    if debut[4:8] == b'ftyp':
        return 'audio/mp4'
    return None


def message_json(msg):
    """Format envoyé au navigateur."""
    return {
        'id': msg.id,
        'contenu': msg.contenu,
        'auteur_guest': msg.auteur_guest,
        'auteur_user_id': msg.auteur_user_id,
        'cree_le': msg.cree_le.strftime('%H:%M'),
        'type_msg': msg.type,
        'cadeau': msg.cadeau,
        'cle': msg.cle,
    }


def diffuser(discussion_id, evenement):
    async_to_sync(get_channel_layer().group_send)(f'chat_{discussion_id}', evenement)


def effacer_audios(messages):
    for msg in messages.exclude(audio=''):
        msg.audio.delete(save=False)
        msg.est_supprime = True
        msg.save(update_fields=['audio', 'est_supprime'])


def terminer(discussion, contenu='La discussion est terminée.'):
    """Ferme la discussion, efface les audios et prévient l'autre personne."""
    from amis.models import Amitie
    ferme = Discussion.objects.filter(pk=discussion.pk, statut='active').update(
        statut='terminee', terminee_le=timezone.now())
    if not ferme:
        return
    Amitie.objects.filter(discussion=discussion, statut='acceptee').update(statut='finie')
    effacer_audios(discussion.messages.all())
    discussion.parties.filter(statut='invitation').update(statut='refusee')
    discussion.parties.filter(statut='en_cours').update(statut='terminee')
    Message.objects.create(discussion=discussion, type='systeme', contenu=contenu)
    diffuser(discussion.pk, {'type': 'system_event', 'event': 'quitte'})
