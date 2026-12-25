"""Morpion caché : chacun son tour, on ouvre une case pour trouver un ✕.

Celui qui a trouvé le plus de ✕ à la fin du temps gagne.
"""
import random

COTE, CROIX, RONDS = 8, 16, 20     # grille 8 × 8 : 16 ✕ à trouver, 20 ◯ pour tromper, 28 vides
DUREE_TOUR, DUREE_PARTIE = 3, 90   # secondes
MARGE = 1.0                        # tolérance réseau


def commencer(premier, t):
    dessous = ['x'] * CROIX + ['o'] * RONDS + [''] * (COTE * COTE - CROIX - RONDS)
    random.shuffle(dessous)
    return {'phase': 'jeu', 'dessous': dessous, 'trouvees': {}, 'tour': premier, 'dernier': None,
            'debut': t, 'debut_tour': t, 'numero': 0}


def _passer(d, t):
    d.update(tour='2' if d['tour'] == '1' else '1', debut_tour=t, numero=d['numero'] + 1)


def jouer(d, role, coup, case, t):
    ecoule, tour = t - d['debut'], t - d['debut_tour']
    if coup.get('type') == 'temps':
        if ecoule >= DUREE_PARTIE:
            d['phase'] = 'fini'
            return True
        # Le numéro évite qu'un message en retard fasse passer le tour suivant
        if coup.get('numero') == d['numero'] and tour >= DUREE_TOUR:
            d['dernier'] = {'case': None, 'signe': 'temps', 'par': d['tour']}
            _passer(d, t)
            return True
        return False
    if (case is None or d['tour'] != role or str(case) in d['trouvees']
            or ecoule > DUREE_PARTIE + MARGE or tour > DUREE_TOUR + MARGE):
        return False
    signe = d['dessous'][case]
    d['dernier'] = {'case': case, 'signe': signe or 'vide', 'par': role}
    if signe != 'x':
        _passer(d, t)
        return True
    d['trouvees'][str(case)] = role
    d['score'][role] += 1
    d.update(debut_tour=t, numero=d['numero'] + 1)
    if len(d['trouvees']) == CROIX:
        d['phase'] = 'fini'
    return True


def vue(d, role, t):
    """Seuls les ✕ trouvés et la dernière case essayée sont montrés."""
    fini, dernier = d['phase'] == 'fini', d['dernier']
    grille = []
    for i, signe in enumerate(d['dessous']):
        par = d['trouvees'].get(str(i))
        grille.append('moi' if par == role else 'autre' if par else 'rate' if fini and signe == 'x' else '')
    return {
        'grille': grille, 'mon_tour': not fini and d['tour'] == role, 'numero': d['numero'],
        'reste': CROIX - len(d['trouvees']), 'duree_tour': DUREE_TOUR,
        'restant': max(0, round(DUREE_TOUR - (t - d['debut_tour']), 2)),
        'restant_partie': max(0, round(DUREE_PARTIE - (t - d['debut']), 2)),
        'dernier': dernier and {'case': dernier['case'], 'signe': dernier['signe'], 'moi': dernier['par'] == role},
    }
