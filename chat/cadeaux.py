"""Cadeaux animés envoyés pendant une discussion. Ce sont des images : aucun argent n'est échangé."""
import random

# code : (emoji, nom, réservé aux abonnés)
CADEAUX = {
    'coeur': ('❤️', 'un cœur', False),
    'rose': ('🌹', 'une rose', False),
    'diamant': ('💎', 'un diamant', True),
    'couronne': ('👑', 'une couronne', True),
    'surprise': ('🎁', 'un cadeau surprise', True),
}
# Ce qu'on peut trouver dans le cadeau surprise
SURPRISES = {
    'lion': ('🦁', 'un lion'), 'fusee': ('🚀', 'une fusée'), 'ourson': ('🧸', 'un ourson'),
    'gateau': ('🎂', 'un gâteau'), 'etoile': ('🌟', 'une étoile'), 'trophee': ('🏆', 'un trophée'),
    'feu': ('🎆', 'un feu d’artifice'), 'papillon': ('🦋', 'un papillon'),
}
LISTE = [{'code': c, 'emoji': e, 'nom': n, 'premium': p} for c, (e, n, p) in CADEAUX.items()]


def tirer(code):
    """Texte enregistré dans le message : le contenu de la surprise est choisi ici, une fois pour toutes."""
    return f'surprise:{random.choice(list(SURPRISES))}' if code == 'surprise' else code


def decrire(contenu):
    """{'emoji', 'nom', 'surprise'} à partir du texte enregistré."""
    code, _, dedans = contenu.partition(':')
    if dedans in SURPRISES:
        emoji, nom = SURPRISES[dedans]
        return {'emoji': emoji, 'nom': nom, 'surprise': True}
    emoji, nom, _ = CADEAUX.get(code, ('🎁', 'un cadeau', False))
    return {'emoji': emoji, 'nom': nom, 'surprise': False}
