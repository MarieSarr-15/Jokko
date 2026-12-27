"""Règles des jeux.

Une partie est un dictionnaire enregistré en JSON. Les joueurs s'appellent '1' et '2'
('1' seulement en solo). `jouer` applique un coup et `vue` donne à un joueur
uniquement ce qu'il a le droit de voir : jamais la bonne réponse avant l'heure.
"""
import random
import time

from . import annonces, morpion, mots_meles, pierre_feuille

A_QUESTIONS = ('quiz', 'vf', 'calcul', 'preferes', 'compat')
DUREES = {'quiz': 15, 'vf': 15, 'calcul': 5}
DUREES_DUO = {'vf': 7}  # à deux, on joue plus vite
MARGE = 1.0          # tolérance réseau, en secondes
PAUSE_CORRECTION = 3.5
CARTES = [
    ('🦁', 'Lion'), ('🥁', 'Tambour'), ('🛶', 'Pirogue'), ('🐟', 'Poisson'),
    ('🥭', 'Mangue'), ('⚽', 'Football'), ('🌴', 'Palmier'), ('🥜', 'Arachide'),
    ('🐘', 'Éléphant'), ('🍚', 'Riz'), ('🌅', 'Coucher de soleil'), ('🍵', 'Ataya'),
    ('🐑', 'Mouton'), ('🌶️', 'Piment'), ('🐪', 'Dromadaire'), ('👑', 'Couronne'),
]
NIVEAUX = {'facile': 6, 'moyen': 8, 'difficile': 12}
TEMPS_MEMORY = {'facile': 45, 'moyen': 75, 'difficile': 120}   # secondes


def autre(role):
    return '2' if role == '1' else '1'


def _duree(d):
    """Secondes par question, None si le jeu est sans chrono."""
    duo = DUREES_DUO.get(d['moteur']) if len(d['joueurs']) > 1 else None
    return duo or DUREES.get(d['moteur'])


def generer_calculs(n=10):
    """Calculs aléatoires avec trois propositions, sans deux fois le même."""
    items, vus = [], set()
    while len(items) < n:
        op = random.choice('+-×')
        if op == '+':
            a, b = random.randint(11, 79), random.randint(11, 79)
            res = a + b
        elif op == '-':
            a, b = random.randint(30, 99), random.randint(5, 29)
            res = a - b
        else:
            a, b = random.randint(3, 12), random.randint(3, 9)
            res = a * b
        texte = f'{a} {op.replace("-", "−")} {b} = ?'
        if texte in vus:
            continue
        vus.add(texte)
        ecarts = random.sample([-10, -3, -2, -1, 1, 2, 3, 10], 8)
        fausses = [res + e for e in ecarts if res + e > 0][:2]
        options = [str(x) for x in (res, *fausses)]
        random.shuffle(options)
        items.append({'texte': texte, 'options': options, 'bonne': options.index(str(res)),
                      'explication': texte.replace('?', str(res))})
    return items


def nouvelle(moteur, joueurs, items=None, niveau=None, premier='1'):
    """État de départ. `items` : questions, ou {'action': [...], 'verite': [...]}."""
    d = {'moteur': moteur, 'joueurs': joueurs, 'phase': 'question',
         'score': {j: 0 for j in joueurs}}
    if moteur in A_QUESTIONS:
        d.update(items=items, index=0, debut=time.time(), rep={}, temps={}, communs=0)
    elif moteur == 'morpion':
        d.update(morpion.commencer(premier, time.time()))
    elif moteur == 'pfc':
        d.update(pierre_feuille.commencer(time.time()))
    elif moteur == 'mots':
        d.update(mots_meles.commencer(niveau))
    elif moteur == 'aov':
        d.update(phase='choix', items=items, index=0, total=10, tour=premier, genre='', texte='')
    elif moteur == 'memory':
        tirage = random.sample(CARTES, NIVEAUX[niveau]) * 2
        random.shuffle(tirage)
        d.update(phase='jeu', niveau=niveau, cartes=tirage, coups=0,
                 debut=time.time(), duree=TEMPS_MEMORY[niveau])
    return d


def _entier(valeur, maxi):
    """Entier valide entre 0 et maxi exclu, sinon None (les coups viennent du navigateur)."""
    if isinstance(valeur, int) and not isinstance(valeur, bool) and 0 <= valeur < maxi:
        return valeur
    return None


def jouer(d, role, coup, maintenant=None):
    """Applique un coup. Retourne True si la partie a changé."""
    if d['phase'] == 'fini' or role not in d['joueurs'] or not isinstance(coup, dict):
        return False
    t = maintenant if maintenant is not None else time.time()
    if d.get('annonce'):
        return annonces.jouer(d, role, coup, t)
    if d['moteur'] in A_QUESTIONS:
        return _jouer_question(d, role, coup, t)
    if d['moteur'] == 'morpion':
        return morpion.jouer(d, role, coup, _entier(coup.get('case'), len(d['dessous'])), t)
    if d['moteur'] == 'pfc':
        return pierre_feuille.jouer(d, role, coup, _entier(coup.get('case'), pierre_feuille.CASES), t)
    if d['moteur'] == 'mots':
        return mots_meles.jouer(d, coup, _entier, t)
    if d['moteur'] == 'memory':
        return _jouer_memory(d, coup, t)
    return _jouer_aov(d, role, coup)


# --- Quiz, vrai ou faux, calcul, tu préfères, compatibilité ---

def _jouer_question(d, role, coup, t):
    # L'index évite qu'un message en retard s'applique à la question suivante
    if coup.get('index') != d['index']:
        return False
    genre, duree = coup.get('type'), _duree(d)
    ecoule = t - d['debut']
    if genre == 'repondre' and d['phase'] == 'question' and role not in d['rep']:
        choix = _entier(coup.get('choix'), len(d['items'][d['index']]['options']))
        if choix is None:
            return False
        trop_tard = duree is not None and ecoule > duree + MARGE
        d['rep'][role] = None if trop_tard else choix
        d['temps'][role] = ecoule
        if len(d['rep']) == len(d['joueurs']):
            _corriger(d, t)
        return True
    if genre == 'temps' and d['phase'] == 'question' and duree and ecoule >= duree:
        for j in d['joueurs']:
            d['rep'].setdefault(j, None)
        _corriger(d, t)
        return True
    if genre == 'suite' and d['phase'] == 'correction':
        if len(d['joueurs']) > 1 and ecoule < PAUSE_CORRECTION - 1:
            return False
        if d['index'] + 1 >= len(d['items']):
            d['phase'] = 'fini'
        else:
            d.update(phase='question', index=d['index'] + 1, debut=t, rep={}, temps={})
        return True
    return False


def _corriger(d, t):
    bonne = d['items'][d['index']].get('bonne')
    if bonne is None:
        reponses = list(d['rep'].values())
        if reponses[0] is not None and len(set(reponses)) == 1:
            d['communs'] += 1
    else:
        justes = [j for j in d['joueurs'] if d['rep'].get(j) == bonne]
        for j in justes:
            d['score'][j] += 1
        if d['moteur'] == 'calcul' and justes:
            d['score'][min(justes, key=lambda j: d['temps'][j])] += 1
    d.update(phase='correction', debut=t)


# --- Action ou vérité ---

def _jouer_aov(d, role, coup):
    genre = coup.get('type')
    if d['phase'] == 'choix' and genre == 'choisir' and role == d['tour']:
        if coup.get('valeur') not in ('action', 'verite'):
            return False
        d['genre'] = coup['valeur']
        d['texte'] = d['items'][d['genre']][d['index']]
        d['phase'], d['reponse'] = 'defi', ''
        return True
    if d['phase'] == 'defi':
        if genre == 'ecrire' and role == d['tour'] and not d.get('reponse'):
            texte = coup.get('texte')
            texte = texte.strip()[:500] if isinstance(texte, str) else ''
            d['reponse'] = texte
            return bool(texte)
        # On ne valide qu'une fois la réponse reçue
        valide = genre == 'valider' and role != d['tour'] and d.get('reponse')
        if not valide and not (genre == 'passer' and role == d['tour']):
            return False
        if valide:
            d['score'][d['tour']] += 1
        d['index'] += 1
        if d['index'] >= d['total']:
            d['phase'] = 'fini'
        else:
            d.update(phase='choix', tour=autre(d['tour']), genre='', texte='')
        return True
    return False


# --- Memory : joué dans le navigateur, seul le résultat est enregistré ---

def _jouer_memory(d, coup, t):
    paires, duree = len(d['cartes']) // 2, d.get('duree')   # pas de temps sur les anciennes parties
    coups, ecoule = _entier(coup.get('coups'), 10000), t - d.get('debut', t)
    if coups is None:
        return False
    if coup.get('type') == 'fini' and coups >= paires and (not duree or ecoule <= duree + 5 * MARGE):
        d.update(phase='fini', coups=coups, trouvees=paires, gagne=True)
        return True
    if coup.get('type') in ('temps', 'fini') and duree and ecoule >= duree:
        trouvees = _entier(coup.get('trouvees'), paires + 1) or 0
        d.update(phase='fini', coups=coups, trouvees=min(trouvees, coups), gagne=False)
        return True
    return False


# --- Ce que voit un joueur ---

def vue(d, role, maintenant=None):
    t = maintenant if maintenant is not None else time.time()
    if d.get('annonce'):
        return annonces.vue(d, role)
    adv, phase, moteur = autre(role), d['phase'], d['moteur']
    solo = len(d['joueurs']) == 1
    v = {'moteur': moteur, 'phase': phase, 'solo': solo,
         'score': {'moi': d['score'][role], 'autre': d['score'].get(adv, 0)}}
    if moteur in A_QUESTIONS:
        item = d['items'][d['index']]
        v.update(index=d['index'], total=len(d['items']), texte=item['texte'],
                 options=item['options'], communs=d['communs'],
                 comparaison=item.get('bonne') is None)
        if phase == 'question':
            duree = _duree(d)
            v.update(duree=duree, jai_repondu=role in d['rep'], autre_a_repondu=adv in d['rep'],
                     ma_reponse=d['rep'].get(role))
            if duree:
                v['restant'] = max(0, round(duree - (t - d['debut']), 2))
        elif phase == 'correction':
            v.update(ma_reponse=d['rep'].get(role), autre_reponse=d['rep'].get(adv),
                     bonne=item.get('bonne'), explication=item.get('explication', ''),
                     pause=PAUSE_CORRECTION)
    elif moteur == 'morpion':
        v.update(morpion.vue(d, role, t))
    elif moteur == 'pfc':
        v.update(pierre_feuille.vue(d, role, t))
    elif moteur == 'mots':
        v.update(mots_meles.vue(d))
    elif moteur == 'aov':
        v.update(index=min(d['index'], d['total'] - 1), total=d['total'],
                 mon_tour=d['tour'] == role, genre=d['genre'], texte=d['texte'], reponse=d.get('reponse', ''))
    elif moteur == 'memory':
        v.update(cartes=d['cartes'], niveau=d['niveau'], coups=d['coups'], duree=d.get('duree'),
                 trouvees=d.get('trouvees', len(d['cartes']) // 2), gagne=d.get('gagne', True))
        if phase == 'jeu' and d.get('duree'):
            v['restant'] = max(0, round(d['duree'] - (t - d['debut']), 2))
    if phase == 'fini':
        v['resultat'] = _resultat(d, role, solo)
        if moteur in ('preferes', 'compat'):
            v['pourcentage'] = round(100 * d['communs'] / len(d['items']))
    return v


def _resultat(d, role, solo):
    if solo or d['moteur'] in ('preferes', 'compat', 'aov'):
        return 'fini'
    moi, lui = d['score'][role], d['score'][autre(role)]
    return 'gagne' if moi > lui else 'perdu' if moi < lui else 'egalite'
