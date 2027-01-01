"""Compte donné au téléphone, et passage d'un compte à l'autre."""
from datetime import timedelta

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.contrib.auth import login
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from amis.models import Amitie, Appareil
from chat.models import Discussion, Message
from games.models import Partie, PartieSolo
from matching.models import FileAttente
from moderation.models import Blocage, Signalement, Suggestion
from mystere.models import MessageMystere

from .models import Utilisateur
from .pseudos import enregistrer_avec_pseudo

DELAI = timedelta(hours=24)   # une discussion finie depuis peu peut encore donner un ami


@transaction.atomic
def rattacher_invite(guest_id, user):
    """Donne au membre ce qu'il faisait en invité, pour ne pas perdre sa discussion en se connectant."""
    if not guest_id:
        return
    for moi, lui in (('participant1', 'participant2'), ('participant2', 'participant1')):
        discussions = Discussion.objects.filter(
            Q(statut='active') | Q(terminee_le__gte=timezone.now() - DELAI) | Q(amitie__statut='demande'),
            **{f'{moi}_guest': guest_id})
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
    # Un blocage ou un signalement suit la personne quand elle reçoit son compte
    if Blocage.objects.filter(bloqueur_user=None, bloqueur_guest='', bloque_guest=guest_id).exists():
        Utilisateur.objects.filter(pk=user.pk, is_superuser=False).update(is_suspended=True, suspension_until=None)
    Blocage.objects.filter(bloqueur_guest=guest_id).update(bloqueur_user=user, bloqueur_guest='')
    Blocage.objects.filter(bloque_guest=guest_id).exclude(bloqueur_user=None, bloqueur_guest='').update(
        bloque_user=user, bloque_guest='')
    Signalement.objects.filter(signale_guest=guest_id).update(signale_user=user, signale_guest='')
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
    Appareil.objects.filter(utilisateur=ancien).update(utilisateur=user)
    Amitie.objects.filter(demandeur=ancien).update(demandeur=user)
    Blocage.objects.filter(bloqueur_user=ancien).update(bloqueur_user=user)
    Blocage.objects.filter(bloque_user=ancien).update(bloque_user=user)
    Signalement.objects.filter(signale_user=ancien).update(signale_user=user)
    Suggestion.objects.filter(utilisateur=ancien).update(utilisateur=user)
    FileAttente.objects.filter(utilisateur=ancien, statut__in=('en_attente', 'matched')).update(utilisateur=user)
    mysteres = MessageMystere.objects.exclude(Q(auteur=user) | Q(destinataire=user))
    for role in ('auteur', 'destinataire'):
        for pk in list(mysteres.filter(**{role: ancien}).values_list('pk', flat=True)):
            MessageMystere.objects.filter(pk=pk).update(**{role: user})
            MessageMystere.objects.filter(pk=pk, a_prevenir=ancien).update(a_prevenir=user)
    Utilisateur.objects.filter(pk=ancien.pk).update(is_active=False)
