"""Signalements des salons et des messages mystère, et décisions de l'admin."""
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone

from accounts.membres import Refus, exiger_membre
from accounts.models import Utilisateur
from mystere.models import MessageMystere
from salons.models import MessageSalon

from .models import Signalement, Suggestion

SUGGESTIONS_JOUR = 3


def signaler_salon(user, code, message_id):
    if not isinstance(message_id, int) or isinstance(message_id, bool):
        raise Refus('Message introuvable.')
    message = (MessageSalon.objects.filter(pk=message_id, salon=code, est_supprime=False)
               .select_related('auteur').first())
    if not message or message.auteur.utilisateur_id == user.pk:
        raise Refus('Tu ne peux pas signaler ce message.')
    # Une seule fois par personne et par message
    Signalement.objects.get_or_create(
        signaleur_user=user, message_salon=message,
        defaults={'signale_user_id': message.auteur.utilisateur_id, 'description': message.contenu})


@transaction.atomic
def signaler_mystere(user, pk):
    """Le message reçu, ou la réponse reçue. L'échange s'arrête tout de suite."""
    user = exiger_membre(user)
    m = MessageMystere.objects.select_for_update().filter(pk=pk, statut__in=('recu', 'repondu')).first()
    if not m or user.pk not in (m.auteur_id, m.destinataire_id) or (m.auteur_id == user.pk and m.statut != 'repondu'):
        raise Refus('Ce message n’est plus disponible.')
    envoye = m.auteur_id == user.pk
    Signalement.objects.create(
        signaleur_user=user, message_mystere=m,
        signale_user_id=m.destinataire_id if envoye else m.auteur_id,
        description=m.reponse if envoye else m.contenu)
    m.statut = 'retire'
    m.save(update_fields=['statut'])


def a_traiter():
    return (Signalement.objects.filter(statut='nouveau')
            .select_related('signale_user', 'message_salon'))


def bloques():
    return Utilisateur.objects.filter(is_suspended=True).order_by('pseudonyme')


def decider(pk, choix):
    """`supprimer` le message, `bloquer` la personne (et supprimer), ou `ignorer`."""
    from salons.services import supprimer
    s = get_object_or_404(Signalement.objects.select_related('signale_user', 'message_salon'), pk=pk)
    if choix in ('supprimer', 'bloquer') and s.message_salon:
        supprimer(s.message_salon)
    if choix == 'bloquer' and s.signale_user and not s.signale_user.is_superuser:
        Utilisateur.objects.filter(pk=s.signale_user_id).update(is_suspended=True, suspension_until=None)
        MessageMystere.objects.filter(
            auteur=s.signale_user_id, statut__in=('attente', 'recu')).update(statut='retire')
    pareils = Signalement.objects.filter(statut='nouveau')
    # Le même message signalé par plusieurs personnes se règle en une fois
    pareils = pareils.filter(message_salon=s.message_salon_id) if s.message_salon_id else pareils.filter(pk=s.pk)
    pareils.update(statut='rejete' if choix == 'ignorer' else 'traite')
    return s


def debloquer(pk):
    Utilisateur.objects.filter(pk=pk).update(is_suspended=False, suspension_until=None)


def suggerer(session, contenu):
    contenu = (contenu or '').strip()
    if not contenu or len(contenu) > 500:
        raise Refus('Écris ta suggestion en 500 caractères au maximum.')
    if Suggestion.objects.filter(session=session, cree_le__date=timezone.localdate()).count() >= SUGGESTIONS_JOUR:
        raise Refus('Merci, tu as déjà envoyé plusieurs suggestions aujourd’hui. Reviens demain !')
    return Suggestion.objects.create(session=session, contenu=contenu)


def suggestions():
    """Toutes les suggestions, les nouvelles d'abord."""
    return Suggestion.objects.order_by('lu', '-id')[:200]


def nouvelles_suggestions():
    return Suggestion.objects.filter(lu=False).count()


def repondre_suggestion(pk, reponse):
    reponse = (reponse or '').strip()
    if not reponse or len(reponse) > 1000:
        raise Refus('Écris ta réponse en 1000 caractères au maximum.')
    Suggestion.objects.filter(pk=pk).update(reponse=reponse, reponse_vue=False, lu=True)


def mes_suggestions(user, session):
    moi = Q(session=session)
    if user.is_authenticated:
        moi |= Q(utilisateur=user.pk)
    return Suggestion.objects.filter(moi)


def reponse_attend(user, session):
    return mes_suggestions(user, session).exclude(reponse='').filter(reponse_vue=False).exists()


def suggestion_lue(pk):
    Suggestion.objects.filter(pk=pk).update(lu=True)
