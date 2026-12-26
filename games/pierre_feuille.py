"""Pierre, feuille, ciseaux : les trouver tous les trois dans une grille pleine d'emojis.

La grille est la même pour les deux joueurs. Le premier qui touche les 3 marque le point.
"""
import random

CIBLES = ('pierre', 'feuille', 'ciseaux')
# Emojis pour tromper : rien qui ressemble à une pierre, une feuille ou des ciseaux
LEURRES = ('🔥 💧 🍎 ⚽ 🐟 🌙 🎈 🍋 ⭐ 🚗 🎵 🐘 🥭 🌴 👑 🎁 🍌 🐪 🔑 🌸 🦁 🍉 🚀 🎯 🐢 🍇 ☂️ 🏀 🐝 🍩 '
           '🌈 🐔 🥕 🚲 🎸 🐬 🍓 ⏰ 🦋 🍟').split()
CASES = 30
OBJECTIF = 5
DUREE_CHOIX, DUREE_RESULTAT = 5, 3   # secondes
MARGE = 1.0                          # tolérance réseau
VIDES_MAX = 3                        # tours de suite sans rien trouver : la partie s'arrête


def _grille():
    grille = [*CIBLES, *random.sample(LEURRES, CASES - len(CIBLES))]
    random.shuffle(grille)
    return grille


def commencer(t):
    return {'phase': 'choix', 'debut': t, 'numero': 1, 'grille': _grille(),
            'touches': {'1': [], '2': []}, 'gagnant': None, 'vides': 0}


def _trouves(d, role):
    return [d['grille'][c] for c in d['touches'][role] if d['grille'][c] in CIBLES]


def _finir_tour(d, t):
    a, b = len(_trouves(d, '1')), len(_trouves(d, '2'))
    gagnant = '1' if a > b else '2' if b > a else None
    if gagnant:
        d['score'][gagnant] += 1
    d.update(phase='resultat', debut=t, gagnant=gagnant, vides=0 if a or b else d['vides'] + 1)


def jouer(d, role, coup, case, t):
    # Le numéro évite qu'un message en retard s'applique au tour suivant
    if coup.get('numero') != d['numero']:
        return False
    genre, ecoule = coup.get('type'), t - d['debut']
    if d['phase'] == 'choix':
        if genre == 'toucher':
            if case is None or case in d['touches'][role] or ecoule > DUREE_CHOIX + MARGE:
                return False
            d['touches'][role].append(case)
            if len(_trouves(d, role)) == len(CIBLES):
                _finir_tour(d, t)
            return True
        if genre == 'temps' and ecoule >= DUREE_CHOIX:
            _finir_tour(d, t)
            return True
    elif d['phase'] == 'resultat' and genre == 'temps' and ecoule >= DUREE_RESULTAT:
        if max(d['score'].values()) >= OBJECTIF or d['vides'] >= VIDES_MAX:
            d['phase'] = 'fini'
        else:
            d.update(phase='choix', debut=t, numero=d['numero'] + 1, grille=_grille(),
                     touches={'1': [], '2': []}, gagnant=None)
        return True
    return False


def vue(d, role, t):
    autre, phase = '2' if role == '1' else '1', d['phase']
    v = {'numero': d['numero'], 'objectif': OBJECTIF, 'trouves': _trouves(d, role),
         'autre_trouves': len(_trouves(d, autre))}
    if phase != 'fini':
        duree = DUREE_CHOIX if phase == 'choix' else DUREE_RESULTAT
        v.update(grille=d['grille'], touches=d['touches'][role],
                 duree=duree, restant=max(0, round(duree - (t - d['debut']), 2)))
    if phase == 'resultat':
        v['gagnant'] = d['gagnant'] and ('moi' if d['gagnant'] == role else 'autre')
    return v
