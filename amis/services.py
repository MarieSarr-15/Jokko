"""Demandes d'ami, liste « Mes discussions » et messages non lus."""
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Count, F, Max, Q
from django.utils import timezone

from accounts.membres import Refus, exiger_membre, membre
from chat.models import Discussion, Message
from chat.services import diffuser, terminer
from games.services import role_dans
from matching.services import _est_bloque
from moderation.services import separer

from . import notifs
from .models import Amitie

DELAI = timedelta(hours=24)   # après la fin d'une discussion, on peut encore demander
LIMITE_DERNIERS = 20


def _participe(user, guest_id):
    user = membre(user)
    if user:
        return Q(participant1_user=user) | Q(participant2_user=user)
    if guest_id:
        return Q(participant1_guest=guest_id) | Q(participant2_guest=guest_id)
    return Q(pk=None)


def _amis(user):
    return Discussion.objects.filter(_participe(user, ''), type_match='ami', statut='active')


def sont_amis(a, b):
    return bool(a and b) and _amis(a).filter(_participe(b, '')).exists()


def _exiger_place(user):
    if not user.est_premium and _amis(user).count() >= settings.AMIS_GRATUITS:
        raise Refus(f'Tu as déjà {settings.AMIS_GRATUITS} amis. Abonne-toi pour en avoir sans limite.', premium=True)


def _pseudo(user):
    return user.get_display_name() if user else 'Inconnu'


def lien(discussion, user, guest_id):
    """Où en est l'amitié, vu par cette personne : rien, envoyee, recue ou amis."""
    amitie = Amitie.objects.filter(discussion=discussion).select_related('demandeur').first()
    moi = membre(user)
    if not amitie or amitie.statut == 'finie':
        return {'etat': 'rien'}
    if amitie.statut == 'acceptee':
        return {'etat': 'amis', 'pseudo': _pseudo(discussion.get_autre(user=moi, guest_id=guest_id)[0])}
    if moi and amitie.demandeur_id == moi.pk:
        return {'etat': 'envoyee'}   # un refus ne se dit pas
    if amitie.statut == 'refusee':
        return {'etat': 'rien'}
    return {'etat': 'recue', 'pseudo': _pseudo(amitie.demandeur)}


def _prete(discussion, user):
    """L'autre personne, si une amitié est encore possible."""
    if not role_dans(discussion, user, ''):
        raise Refus('Cette discussion n’est plus disponible.')
    autre, autre_guest = discussion.get_autre(user=user)
    if not (autre or autre_guest) or _est_bloque(user, '', autre, autre_guest):
        raise Refus('Cette personne n’est plus disponible.')
    if sont_amis(user, autre):
        raise Refus('Vous êtes déjà amis.')
    return autre


@transaction.atomic
def demander(discussion, user):
    """Demande à devenir amis. Si l'autre l'avait déjà demandé, c'est un oui. Retourne l'état."""
    user = exiger_membre(user)
    discussion = Discussion.objects.select_for_update().get(pk=discussion.pk)
    _prete(discussion, user)
    amitie = Amitie.objects.filter(discussion=discussion).first()
    if amitie and amitie.statut == 'finie':
        raise Refus('Cette personne n’est plus disponible.')
    if amitie and amitie.demandeur_id == user.pk:
        return 'envoyee'
    if amitie:
        accepter(discussion, user)
        return 'amis'
    if discussion.statut != 'active' and discussion.terminee_le < timezone.now() - DELAI:
        raise Refus('C’est trop tard : cette discussion est finie depuis plus d’un jour.')
    _exiger_place(user)
    Amitie.objects.create(discussion=discussion, demandeur=user)
    notifs.demande(discussion, user)
    transaction.on_commit(lambda: diffuser(discussion.pk, {'type': 'ami_event'}))
    return 'envoyee'


@transaction.atomic
def accepter(discussion, user):
    """Les deux sont d'accord : la discussion revient et ne se ferme plus."""
    user = exiger_membre(user)
    discussion = Discussion.objects.select_for_update().get(pk=discussion.pk)
    autre = _prete(discussion, user)
    amitie = Amitie.objects.filter(discussion=discussion, statut__in=('demande', 'refusee')).first()
    if not amitie or not autre or amitie.demandeur_id == user.pk:
        raise Refus('Cette demande n’est plus disponible.')
    _exiger_place(user)
    try:
        _exiger_place(autre)
    except Refus:
        raise Refus(f'{_pseudo(autre)} a trop d’amis pour le moment.') from None
    amitie.statut, amitie.reponse_vue = 'acceptee', False
    amitie.save(update_fields=['statut', 'reponse_vue'])
    discussion.messages.filter(type='systeme').delete()   # « La discussion est terminée »
    Message.objects.create(discussion=discussion, type='systeme',
                           contenu='🎉 Vous êtes amis ! Cette discussion est gardée dans « Mes discussions ».')
    fin = discussion.messages.aggregate(m=Max('pk'))['m']
    Discussion.objects.filter(pk=discussion.pk).update(
        type_match='ami', statut='active', terminee_le=None, vu_p1=fin, vu_p2=fin)
    notifs.acceptee(discussion, autre, user)
    transaction.on_commit(lambda: diffuser(discussion.pk, {'type': 'ami_event'}))


def refuser(discussion, user, guest_id):
    amities = Amitie.objects.filter(discussion=discussion, statut='demande')
    if membre(user):
        amities = amities.exclude(demandeur=user)
    amities.update(statut='refusee')


def retirer(discussion, user, bloquer=False):
    """Fin de l'amitié. La discussion disparaît chez les deux."""
    if bloquer:
        separer(user, '', *discussion.get_autre(user=user))
    terminer(discussion)


def marquer_vu(discussion_id, role):
    """Tout est lu jusqu'au dernier message."""
    fin = Message.objects.filter(discussion=discussion_id).aggregate(m=Max('pk'))['m'] or 0
    Discussion.objects.filter(pk=discussion_id).update(**{f'vu_p{role}': fin})


def reponse_vue(user, **filtre):
    Amitie.objects.filter(demandeur=user, reponse_vue=False, **filtre).update(reponse_vue=True)


def non_lus(user):
    """{discussion: nombre de messages non lus}"""
    if not membre(user):
        return {}
    compte = {}
    for p in ('1', '2'):
        lignes = (Message.objects.filter(
            discussion__type_match='ami', discussion__statut='active', est_supprime=False,
            pk__gt=F(f'discussion__vu_p{p}'), **{f'discussion__participant{p}_user': user})
            .exclude(auteur_user=user).exclude(type='systeme').order_by()
            .values('discussion').annotate(n=Count('pk')))
        compte.update({x['discussion']: x['n'] for x in lignes})
    return compte


def _apercu(message, user):
    if not message:
        return ''
    texte = {'audio': '🎤 Message audio', 'systeme': 'Vous êtes amis 🎉'}.get(message.type)
    if message.type == 'cadeau':
        texte = f'🎁 {message.cadeau["nom"]}'
    texte = texte or message.contenu
    return f'Toi : {texte}' if user and message.auteur_user_id == user.pk else texte


def _derniers_messages(discussions, types=('texte', 'audio', 'cadeau', 'systeme')):
    """{discussion: dernier message}"""
    ids = (Message.objects.filter(discussion__in=discussions, est_supprime=False, type__in=types).order_by()
           .values('discussion').annotate(m=Max('pk')).values_list('m', flat=True))
    return {m.discussion_id: m for m in Message.objects.filter(pk__in=list(ids))}


def mes_amis(user):
    """La liste comme sur WhatsApp : la discussion la plus récente en premier."""
    if not membre(user):
        return []
    discussions = list(_amis(user).select_related('participant1_user', 'participant2_user'))
    messages, nouveaux = _derniers_messages(discussions), non_lus(user)
    liste = [{'id': d.pk, 'pseudo': _pseudo(d.get_autre(user=user)[0]), 'non_lus': nouveaux.get(d.pk, 0),
              'apercu': _apercu(messages.get(d.pk), user),
              'quand': messages[d.pk].cree_le if d.pk in messages else d.cree_le} for d in discussions]
    return sorted(liste, key=lambda x: x['quand'], reverse=True)


def demandes_recues(user, guest_id):
    demandes = (Discussion.objects.filter(_participe(user, guest_id), amitie__statut='demande')
                .select_related('amitie__demandeur').order_by('-amitie__id'))
    if membre(user):
        demandes = demandes.exclude(amitie__demandeur=user)
    return [{'id': d.pk, 'pseudo': _pseudo(d.amitie.demandeur)} for d in demandes]


def derniers_inconnus(user, guest_id):
    """Les inconnus des dernières 24 heures, pour ne pas perdre quelqu'un par accident."""
    limite, moi = timezone.now() - DELAI, membre(user)
    discussions = (Discussion.objects.filter(_participe(user, guest_id))
                   .filter(Q(statut='terminee', terminee_le__gte=limite) | Q(statut='active'))
                   .filter(messages__cree_le__gte=limite, messages__type__in=('texte', 'audio', 'cadeau'))
                   .exclude(type_match='ami').exclude(amitie__statut='finie').distinct()
                   .select_related('participant1_user', 'participant2_user').order_by('-id')[:LIMITE_DERNIERS * 2])
    discussions = list(discussions)
    messages, liste = _derniers_messages(discussions, ('texte', 'audio', 'cadeau')), []
    for d in discussions:
        autre = d.get_autre(user=moi, guest_id=guest_id)
        etat = lien(d, user, guest_id)['etat']
        if (etat == 'recue' or not any(autre) or _est_bloque(moi, '' if moi else guest_id, *autre)
                or sont_amis(moi, autre[0])):
            continue
        m = messages.get(d.pk)
        liste.append({'id': d.pk, 'active': d.statut == 'active', 'etat': etat,
                      'apercu': _apercu(m, moi),
                      'quand': d.terminee_le or (m.cree_le if m else d.cree_le)})
    return liste[:LIMITE_DERNIERS]


def etat(user, guest_id):
    """Petit résumé pour l'annonce en haut des pages."""
    demandes = demandes_recues(user, guest_id)
    nouveaux = non_lus(user)
    accepte = (Amitie.objects.filter(demandeur=user, statut='acceptee', reponse_vue=False)
               .select_related('discussion').first() if membre(user) else None)
    if demandes:
        texte = f'{demandes[0]["pseudo"]} veut t’ajouter en ami'
    elif accepte:
        texte = f'{_pseudo(accepte.discussion.get_autre(user=user)[0])} a accepté ta demande d’ami'
    elif nouveaux:
        n = sum(nouveaux.values())
        texte = 'Tu as un nouveau message' if n == 1 else f'Tu as {n} nouveaux messages'
    else:
        texte = ''
    version = f'{[d["id"] for d in demandes]}{sorted(nouveaux.items())}{accepte.pk if accepte else 0}'
    return {'texte': texte, 'version': version}
