"""Service de mise en relation des inconnus."""
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from chat.models import Discussion, Message
from moderation.models import Blocage

from .models import FileAttente


def _identite(user, guest_id):
    if user and user.is_authenticated and not getattr(user, 'is_guest', False):
        return {'utilisateur': user, 'session_guest_id': ''}
    return {'utilisateur': None, 'session_guest_id': guest_id}


def _est_bloque(a_user, a_guest, b_user, b_guest):
    """Vérifie un blocage dans les deux sens."""
    q = Q()
    if a_user and b_user:
        q |= Q(bloqueur_user=a_user, bloque_user=b_user) | Q(bloqueur_user=b_user, bloque_user=a_user)
    if a_guest and b_guest:
        q |= Q(bloqueur_guest=a_guest, bloque_guest=b_guest) | Q(bloqueur_guest=b_guest, bloque_guest=a_guest)
    if a_user and b_guest:
        q |= Q(bloqueur_user=a_user, bloque_guest=b_guest) | Q(bloqueur_guest=b_guest, bloque_user=a_user)
    if a_guest and b_user:
        q |= Q(bloqueur_guest=a_guest, bloque_user=b_user) | Q(bloqueur_user=b_user, bloque_guest=a_guest)
    return Blocage.objects.filter(q).exists() if q else False


@transaction.atomic
def rejoindre_file(user, guest_id, localite=None):
    """
    Place l'utilisateur en file d'attente et tente un match immédiat.
    Retourne (discussion | None, file_attente).
    """
    ident = _identite(user, guest_id)

    from amis.services import sont_amis

    # Annuler les anciennes files en attente de cette personne
    FileAttente.objects.filter(statut='en_attente', **ident).update(statut='annule')

    ma_file = FileAttente.objects.create(
        localite=localite,
        statut='en_attente',
        **ident,
    )

    # Chercher un partenaire compatible
    candidats = (
        FileAttente.objects
        .select_for_update()
        .filter(statut='en_attente', localite=localite)
        .exclude(pk=ma_file.pk)
        .order_by('cree_le')
    )

    partenaire = None
    for c in candidats:
        # Ne pas matcher avec soi-même
        if ident['utilisateur'] and c.utilisateur_id == ident['utilisateur'].id:
            continue
        if ident['session_guest_id'] and c.session_guest_id == ident['session_guest_id']:
            continue
        if sont_amis(ident['utilisateur'], c.utilisateur):
            continue   # ils se parlent déjà dans « Mes discussions »
        if _est_bloque(
            ident['utilisateur'], ident['session_guest_id'],
            c.utilisateur, c.session_guest_id,
        ):
            continue
        partenaire = c
        break

    if not partenaire:
        return None, ma_file

    # Créer la discussion
    discussion = Discussion.objects.create(
        participant1_user=ma_file.utilisateur,
        participant1_guest=ma_file.session_guest_id,
        participant2_user=partenaire.utilisateur,
        participant2_guest=partenaire.session_guest_id,
        type_match='localite' if localite else 'global',
        localite=localite,
        statut='active',
    )
    Message.objects.create(
        discussion=discussion,
        type='systeme',
        contenu='Vous êtes connectés ! Discutez librement ou lancez un jeu 🎮',
    )

    ma_file.statut = 'matched'
    ma_file.discussion = discussion
    ma_file.save(update_fields=['statut', 'discussion', 'mis_a_jour_le'])
    partenaire.statut = 'matched'
    partenaire.discussion = discussion
    partenaire.save(update_fields=['statut', 'discussion', 'mis_a_jour_le'])

    return discussion, ma_file


def annuler_file(user, guest_id):
    ident = _identite(user, guest_id)
    FileAttente.objects.filter(statut='en_attente', **ident).update(statut='annule')


def derniere_file(user, guest_id):
    """Dernière recherche de la personne (les plus anciennes ne comptent plus)."""
    ident = _identite(user, guest_id)
    return (
        FileAttente.objects
        .filter(**ident)
        .select_related('discussion')
        .order_by('-id')
        .first()
    )
