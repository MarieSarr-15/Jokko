"""Voyage d'un message mystère : envoi, inconnu tiré au hasard, réponse, puis discussion à deux."""
import random
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from accounts.membres import Refus, exiger_membre, membre
from accounts.models import Utilisateur
from chat.models import Discussion, Message
from matching.services import _est_bloque

from .models import MessageMystere

LONGUEUR = 300
ESSAIS = 5                       # après 5 inconnus qui passent, le message s'arrête
OUBLI = timedelta(hours=24)      # pas ouvert depuis un jour : il part chez quelqu'un d'autre


def _texte(contenu):
    contenu = contenu.strip() if isinstance(contenu, str) else ''
    if not contenu or len(contenu) > LONGUEUR:
        raise Refus(f'Écris un message de {LONGUEUR} caractères au maximum.')
    return contenu


def restants(user):
    """Messages mystère qui restent aujourd'hui. None = sans limite."""
    if not membre(user):
        return settings.MYSTERES_JOUR
    if user.est_premium:
        return None
    envoyes = MessageMystere.objects.filter(auteur=user, cree_le__date=timezone.localdate()).count()
    return max(0, settings.MYSTERES_JOUR - envoyes)


def envoyer(user, contenu):
    user = exiger_membre(user)
    contenu = _texte(contenu)
    with transaction.atomic():
        Utilisateur.objects.select_for_update().get(pk=user.pk)
        if restants(user) == 0:
            raise Refus(f'Tu as envoyé tes {settings.MYSTERES_JOUR} messages mystère du jour. '
                        'Reviens demain, ou abonne-toi pour en envoyer sans limite.', premium=True)
        return MessageMystere.objects.create(auteur=user, contenu=contenu)


def _disponibles(user):
    """Messages qui peuvent arriver chez cette personne."""
    oublie = Q(statut='recu', recu_le__lt=timezone.now() - OUBLI)
    return (MessageMystere.objects.filter(Q(statut='attente') | oublie)
            .exclude(auteur=user).exclude(destinataire=user).exclude(passes=user))


def message_recu(user):
    """Le message mystère à ouvrir. S'il n'y en a pas, on en tire un au hasard."""
    recu = MessageMystere.objects.filter(destinataire=user, statut='recu').first()
    if recu or user.is_suspended or not _disponibles(user).exists():
        return recu
    with transaction.atomic():
        candidats = list(_disponibles(user).select_for_update().select_related('auteur')[:50])
        random.shuffle(candidats)
        for m in candidats:
            if _est_bloque(user, '', m.auteur, ''):
                continue
            if m.destinataire_id:
                m.passes.add(m.destinataire_id)
            m.statut, m.destinataire, m.recu_le = 'recu', user, timezone.now()
            m.save(update_fields=['statut', 'destinataire', 'recu_le'])
            return m
    return None


def _le_mien(pk, statuts, **filtre):
    m = (MessageMystere.objects.select_for_update().filter(pk=pk, statut__in=statuts, **filtre).first())
    if not m:
        raise Refus('Ce message n’est plus disponible.')
    return m


@transaction.atomic
def repondre(user, pk, contenu):
    user = exiger_membre(user)
    contenu = _texte(contenu)
    m = _le_mien(pk, ['recu'], destinataire=user)
    m.statut, m.reponse, m.repondu_le = 'repondu', contenu, timezone.now()
    m.a_prevenir_id = m.auteur_id
    m.save(update_fields=['statut', 'reponse', 'repondu_le', 'a_prevenir'])
    return m


@transaction.atomic
def passer(user, pk):
    """Le message repart chez quelqu'un d'autre."""
    m = _le_mien(pk, ['recu'], destinataire=user)
    m.passes.add(user)
    m.statut = 'fini' if m.passes.count() >= ESSAIS else 'attente'
    m.destinataire = m.recu_le = None
    m.save(update_fields=['statut', 'destinataire', 'recu_le'])


def _participant(user):
    return Q(auteur=user) | Q(destinataire=user)


@transaction.atomic
def refuser(user, pk):
    m = MessageMystere.objects.select_for_update().filter(_participant(user), pk=pk, statut='repondu').first()
    if m:
        m.statut = 'fini'
        m.save(update_fields=['statut'])


@transaction.atomic
def accepter(user, pk):
    """Dit oui à la discussion. Retourne la discussion si les deux ont accepté."""
    user = exiger_membre(user)
    m = (MessageMystere.objects.select_for_update()
         .filter(_participant(user), pk=pk, statut__in=('repondu', 'discussion')).first())
    if not m:
        raise Refus('L’inconnu n’est plus disponible.')
    if m.statut == 'discussion':
        return m.discussion
    if m.auteur_id == user.pk:
        m.auteur_ok, m.a_prevenir_id = True, m.destinataire_id
    else:
        m.destinataire_ok, m.a_prevenir_id = True, m.auteur_id
    if m.auteur_ok and m.destinataire_ok:
        m.discussion = Discussion.objects.create(
            participant1_user_id=m.auteur_id, participant2_user_id=m.destinataire_id, type_match='mystere')
        Message.objects.create(discussion=m.discussion, type='systeme',
                               contenu='💌 Vous avez accepté tous les deux. Discutez librement !')
        Message.objects.create(discussion=m.discussion, auteur_user_id=m.auteur_id, contenu=m.contenu)
        Message.objects.create(discussion=m.discussion, auteur_user_id=m.destinataire_id, contenu=m.reponse)
        m.statut = 'discussion'
    m.save(update_fields=['auteur_ok', 'destinataire_ok', 'discussion', 'statut', 'a_prevenir'])
    return m.discussion


def _vue(m, user):
    """Ce que la personne a le droit de voir, sans aucun nom."""
    envoye = m.auteur_id == user.pk
    return {
        'id': m.pk, 'envoye': envoye, 'contenu': m.contenu, 'reponse': m.reponse, 'statut': m.statut,
        'jai_dit_oui': m.auteur_ok if envoye else m.destinataire_ok,
        'il_a_dit_oui': m.destinataire_ok if envoye else m.auteur_ok,
        'discussion_id': m.discussion_id if m.discussion and m.discussion.statut == 'active' else None,
    }


def echanges(user):
    """Mes messages envoyés et ceux auxquels j'ai répondu, les plus récents d'abord."""
    lignes = (MessageMystere.objects.filter(
        Q(auteur=user) | Q(destinataire=user, statut__in=('repondu', 'discussion', 'fini')))
        .exclude(statut='retire').select_related('discussion')[:20])
    return [_vue(m, user) for m in lignes]


def etat(user):
    """Petit résumé pour l'annonce en haut des pages."""
    recu = message_recu(user)
    liste = echanges(user)
    nouveau = MessageMystere.objects.filter(
        a_prevenir=user, statut__in=('repondu', 'discussion')).order_by('-id').first()
    if recu:
        texte = 'Tu as un message mystère'
    elif not nouveau:
        texte = ''
    elif nouveau.statut == 'discussion':
        texte = 'Ta discussion mystère est ouverte'
    elif nouveau.destinataire_ok if nouveau.auteur_id == user.pk else nouveau.auteur_ok:
        texte = 'Un inconnu veut discuter avec toi'
    else:
        texte = 'On a répondu à ton message mystère'
    # Change dès que quelque chose bouge : la page sait alors qu'elle doit se mettre à jour
    version = '-'.join([str(recu.pk if recu else 0)] + [
        f"{e['id']}{e['statut'][:2]}{int(e['il_a_dit_oui'])}{e['discussion_id'] or 0}" for e in liste])
    return {'texte': texte, 'version': version}


def tout_vu(user):
    MessageMystere.objects.filter(a_prevenir=user).update(a_prevenir=None)


def un_message_attend():
    """Pour un visiteur sans compte : y a-t-il vraiment un message à découvrir ?"""
    return MessageMystere.objects.filter(statut='attente').exists()
