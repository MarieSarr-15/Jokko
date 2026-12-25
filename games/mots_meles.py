"""Mots mêlés : fabrication de la grille et vérification des mots trouvés."""
import random
import time

from .contenu.mots import THEMES

DROIT = [(0, 1), (1, 0)]
DIAGONALES = [(1, 1), (1, -1)]
# niveau : (côté de la grille, nombre de mots, directions)
NIVEAUX = {
    'facile': (8, 6, DROIT),
    'moyen': (10, 8, DROIT + DIAGONALES),
    'difficile': (12, 10, [(s * dy, s * dx) for dy, dx in DROIT + DIAGONALES for s in (1, -1)]),
}


def _choisir(theme, cote, nombre):
    """Mots qui tiennent dans la grille et dont aucun n'est caché dans un autre."""
    choisis = []
    for mot in random.sample(THEMES[theme], len(THEMES[theme])):
        if len(mot) <= cote and not any(mot in m or m in mot for m in choisis):
            choisis.append(mot)
            if len(choisis) == nombre:
                break
    return choisis


def _placer(mots, cote, directions):
    """Retourne (grille, positions) ou None si les mots ne rentrent pas."""
    grille, positions = {}, {}
    for mot in sorted(mots, key=len, reverse=True):
        essais = [(y, x, dy, dx) for y in range(cote) for x in range(cote) for dy, dx in directions
                  if 0 <= y + dy * (len(mot) - 1) < cote and 0 <= x + dx * (len(mot) - 1) < cote]
        random.shuffle(essais)
        for y, x, dy, dx in essais:
            cases = [(y + k * dy) * cote + x + k * dx for k in range(len(mot))]
            if all(grille.get(c, l) == l for c, l in zip(cases, mot)):
                grille.update(zip(cases, mot))
                positions[mot] = [cases[0], cases[-1]]
                break
        else:
            return None
    return grille, positions


def commencer(niveau):
    cote, nombre, directions = NIVEAUX[niveau]
    theme, place = random.choice(list(THEMES)), None
    while not place:
        mots = _choisir(theme, cote, nombre)
        place = _placer(mots, cote, directions)
    grille, positions = place
    lettres = ''.join(grille.get(i) or random.choice('AAABCDEEEEFGHIIILLMNNOOPQRRSSTTUUV')
                      for i in range(cote * cote))
    return {'phase': 'jeu', 'niveau': niveau, 'theme': theme, 'cote': cote, 'lettres': lettres,
            'mots': sorted(mots), 'positions': positions, 'trouves': {}, 'debut': time.time(), 'duree': 0}


def cases_entre(cote, de, a):
    """Cases d'une ligne droite entre deux cases, [] si elles ne sont pas alignées."""
    (y1, x1), (y2, x2) = divmod(de, cote), divmod(a, cote)
    ey, ex = y2 - y1, x2 - x1
    n = max(abs(ey), abs(ex))
    if not n or (ey and ex and abs(ey) != abs(ex)):
        return []
    return [(y1 + k * ey // n) * cote + x1 + k * ex // n for k in range(n + 1)]


def jouer(d, coup, entier, t):
    if coup.get('type') == 'abandonner':
        d.update(phase='fini', duree=round(t - d['debut']))
        return True
    if coup.get('type') != 'trouver':
        return False
    total = d['cote'] ** 2
    de, a = entier(coup.get('de'), total), entier(coup.get('a'), total)
    if de is None or a is None:
        return False
    mot = ''.join(d['lettres'][c] for c in cases_entre(d['cote'], de, a))
    mot = next((m for m in (mot, mot[::-1]) if m in d['mots'] and m not in d['trouves']), None)
    if not mot:
        return False
    d['trouves'][mot] = [de, a]
    d['score']['1'] = len(d['trouves'])
    if len(d['trouves']) == len(d['mots']):
        d.update(phase='fini', duree=round(t - d['debut']))
    return True


def vue(d):
    # La place des mots non trouvés n'est jamais envoyée au joueur
    return {k: d[k] for k in ('niveau', 'theme', 'cote', 'lettres', 'mots', 'trouves', 'duree')}
