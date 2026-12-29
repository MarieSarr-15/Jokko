"""Règles des salons : qui écrit, et combien de personnes sont là."""
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.conf import settings
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from accounts.membres import Refus, exiger_membre, membre
from accounts.models import Utilisateur

from .models import MessageSalon, Participant

LONGUEUR = 500
HISTORIQUE = 50

# code : (icône, nom, description)
SALONS = {
    'amitie': ('🤝', 'Amitié', 'Fais connaissance et parle de tout.'),
    'humour': ('😂', 'Humour', 'Blagues, histoires drôles et rigolade.'),
    'amour': ('❤️', 'Amour', 'Parle de tes sentiments et demande conseil.'),
    'etudes': ('📚', 'Études', 'Cours, examens et orientation : on s’entraide.'),
    'divertissement': ('🎬', 'Divertissement', 'Musique, films, séries et football.'),
    'debats': ('🔥', 'Débats', 'Donne ton avis et défends tes idées.'),
}

# Personnes présentes, gardées en mémoire : le site tourne sur un seul serveur
_presents = {code: {} for code in SALONS}


def entrer(code, personne):
    _presents[code][personne] = _presents[code].get(personne, 0) + 1


def sortir(code, personne):
    reste = _presents[code].get(personne, 0) - 1
    if reste > 0:   # la même personne a encore une page ouverte
        _presents[code][personne] = reste
    else:
        _presents[code].pop(personne, None)


def nombre(code):
    return len(_presents[code])


def abonne(user):
    return bool(membre(user) and user.est_premium)


def salon(code):
    icone, nom, description = SALONS[code]
    return {'code': code, 'icone': icone, 'nom': nom, 'description': description,
            'nombre': nombre(code)}


def liste():
    """Les salons où il y a du monde d'abord, pour que les gens se retrouvent."""
    return sorted((salon(code) for code in SALONS), key=lambda s: -s['nombre'])


def restants(user):
    """Messages qui restent aujourd'hui, tous salons ensemble. None = sans limite."""
    if abonne(user):
        return None
    if not membre(user):
        return settings.SALON_MESSAGES_JOUR
    # Un message supprimé compte aussi
    ecrits = MessageSalon.objects.filter(
        auteur__utilisateur=user.pk, cree_le__date=timezone.localdate()).count()
    return max(0, settings.SALON_MESSAGES_JOUR - ecrits)


def en_json(message):
    """`auteur_id` sert au serveur seulement : il n'est jamais envoyé au navigateur."""
    return {'id': message.pk, 'numero': message.auteur.numero, 'contenu': message.contenu,
            'heure': timezone.localtime(message.cree_le).strftime('%H:%M'),
            'auteur_id': message.auteur.utilisateur_id}


def historique(code):
    derniers = (MessageSalon.objects.filter(salon=code, est_supprime=False)
                .select_related('auteur').order_by('-id')[:HISTORIQUE])
    return [en_json(m) for m in reversed(derniers)]


def ecrire(code, user, contenu):
    contenu = contenu.strip() if isinstance(contenu, str) else ''
    if not contenu or len(contenu) > LONGUEUR:
        raise Refus(f'Écris un message de {LONGUEUR} caractères au maximum.')
    user = exiger_membre(user)
    with transaction.atomic():
        # Verrou : deux messages au même moment ne peuvent pas dépasser la limite
        Utilisateur.objects.select_for_update().get(pk=user.pk)
        if restants(user) == 0:
            raise Refus(f'Tu as écrit tes {settings.SALON_MESSAGES_JOUR} messages du jour. '
                        'Reviens demain, ou abonne-toi pour écrire sans limite.', premium=True)
        auteur = Participant.objects.filter(salon=code, utilisateur=user).first()
        if not auteur:
            dernier = Participant.objects.filter(salon=code).aggregate(n=Max('numero'))['n'] or 0
            auteur = Participant.objects.create(salon=code, utilisateur=user, numero=dernier + 1)
        return MessageSalon.objects.create(auteur=auteur, salon=code, contenu=contenu)


def groupe(code):
    return f'salon_{code}'


def supprimer(message):
    """Efface un message, aussi chez les personnes qui ont le salon ouvert."""
    MessageSalon.objects.filter(pk=message.pk).update(est_supprime=True)
    async_to_sync(get_channel_layer().group_send)(
        groupe(message.salon), {'type': 'efface', 'id': message.pk})
