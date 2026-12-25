"""Passage d'invité à membre."""
from django.db import transaction

from chat.models import Discussion, Message
from games.models import Partie, PartieSolo
from matching.models import FileAttente


@transaction.atomic
def rattacher_invite(guest_id, user):
    """Donne au membre ce qu'il faisait en invité, pour ne pas perdre sa discussion en se connectant."""
    if not guest_id:
        return
    for moi, lui in (('participant1', 'participant2'), ('participant2', 'participant1')):
        discussions = Discussion.objects.filter(statut='active', **{f'{moi}_guest': guest_id})
        # Jamais deux fois la même personne dans une discussion
        for pk in list(discussions.exclude(**{f'{lui}_user': user}).values_list('pk', flat=True)):
            Discussion.objects.filter(pk=pk).update(**{f'{moi}_user': user, f'{moi}_guest': ''})
            Message.objects.filter(discussion=pk, auteur_guest=guest_id).update(
                auteur_user=user, auteur_guest='')
            Partie.objects.filter(discussion=pk, lanceur_guest=guest_id).update(
                lanceur_user=user, lanceur_guest='')
    PartieSolo.objects.filter(joueur_guest=guest_id, joueur_user=None).update(
        joueur_user=user, joueur_guest='')
    FileAttente.objects.filter(session_guest_id=guest_id, statut__in=('en_attente', 'matched')).update(
        utilisateur=user, session_guest_id='')
