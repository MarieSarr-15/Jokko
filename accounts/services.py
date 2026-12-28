"""Compte donné au téléphone, et passage d'un compte à l'autre."""
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.contrib.auth import login
from django.db import transaction
from django.db.models import Q

from chat.models import Discussion, Message
from games.models import Partie, PartieSolo
from matching.models import FileAttente
from moderation.models import Suggestion
from mystere.models import MessageMystere

from .models import Utilisateur
from .pseudos import enregistrer_avec_pseudo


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
            # Sa discussion est peut-être ouverte dans un autre onglet : elle doit connaître son pseudo
            transaction.on_commit(lambda pk=pk: async_to_sync(get_channel_layer().group_send)(
                f'chat_{pk}', {'type': 'compte_event', 'guest_id': guest_id}))
    PartieSolo.objects.filter(joueur_guest=guest_id, joueur_user=None).update(
        joueur_user=user, joueur_guest='')
    FileAttente.objects.filter(session_guest_id=guest_id, statut__in=('en_attente', 'matched')).update(
        utilisateur=user, session_guest_id='')


def compte_du_telephone(request):
    """Le compte de la personne. À son premier jeu ou message, on lui en donne un, sans rien demander."""
    if request.user.is_authenticated:
        return request.user
    user = Utilisateur(sans_mail=True)
    user.set_unusable_password()
    enregistrer_avec_pseudo(user)
    login(request, user, backend='django.contrib.auth.backends.ModelBackend')
    rattacher_invite(request.guest_id, user)
    return user


@transaction.atomic
def fusionner(ancien, user):
    """Il avait un pseudo sans mail et retrouve son vrai compte : ce qu'il a fait le suit."""
    for moi, lui in (('participant1', 'participant2'), ('participant2', 'participant1')):
        discussions = Discussion.objects.filter(**{f'{moi}_user': ancien})
        # Jamais deux fois la même personne dans une discussion
        for pk in list(discussions.exclude(**{f'{lui}_user': user}).values_list('pk', flat=True)):
            Discussion.objects.filter(pk=pk).update(**{f'{moi}_user': user})
            Message.objects.filter(discussion=pk, auteur_user=ancien).update(auteur_user=user)
            Partie.objects.filter(discussion=pk, lanceur_user=ancien).update(lanceur_user=user)
    PartieSolo.objects.filter(joueur_user=ancien).update(joueur_user=user)
    Suggestion.objects.filter(utilisateur=ancien).update(utilisateur=user)
    FileAttente.objects.filter(utilisateur=ancien, statut__in=('en_attente', 'matched')).update(utilisateur=user)
    mysteres = MessageMystere.objects.exclude(Q(auteur=user) | Q(destinataire=user))
    for role in ('auteur', 'destinataire'):
        for pk in list(mysteres.filter(**{role: ancien}).values_list('pk', flat=True)):
            MessageMystere.objects.filter(pk=pk).update(**{role: user})
            MessageMystere.objects.filter(pk=pk, a_prevenir=ancien).update(a_prevenir=user)
    Utilisateur.objects.filter(pk=ancien.pk).update(is_active=False)
