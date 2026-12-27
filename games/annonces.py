"""Petite annonce affichée avant chaque jeu : comment ça se passe, en phrases courtes."""

DUO = {
    'quiz': ['Vous répondez tous les deux aux mêmes 10 questions.',
             'Tu as 15 secondes par question. Une bonne réponse donne 1 point.',
             'Le meilleur score gagne.'],
    'vf': ['Une phrase s’affiche : est-ce vrai ou faux ?',
           'Tu as 7 secondes pour répondre. Une bonne réponse donne 1 point.',
           'Après 10 phrases, le meilleur score gagne.'],
    'calcul': ['Un calcul s’affiche avec 3 réponses. Touche la bonne.',
               'Tu as 5 secondes. Le plus rapide gagne 1 point de plus.',
               'Après 10 calculs, le meilleur score gagne.'],
    'morpion': ['Des ✕ sont cachés dans 64 cases.',
                'Chacun son tour, tu as 3 secondes pour ouvrir une case. Si tu trouves un ✕, tu rejoues.',
                'Celui qui trouve le plus de ✕ gagne.'],
    'pfc': ['Une grille pleine d’emojis s’affiche, la même pour vous deux.',
            'Tu as 5 secondes pour toucher les 3 : la pierre, la feuille et les ciseaux.',
            'Le premier qui trouve les 3 gagne le point. À 5 points, la partie est gagnée.'],
    'aov': ['Chacun son tour, choisis Action ou Vérité.',
            'Écris ta réponse, puis l’autre la valide. Un défi validé donne 1 point.',
            'La partie dure 10 tours. Tu peux passer si un défi te gêne.'],
    'preferes': ['Deux choix s’affichent. Touche celui que tu préfères.',
                 'Tu vois le choix de l’autre quand vous avez répondu tous les deux.',
                 'Après 10 choix, vous découvrez vos points communs.'],
    'compat': ['Vous répondez chacun à 10 questions sur vos goûts.',
               'Il n’y a pas de mauvaise réponse : sois franc.',
               'À la fin, vous découvrez votre score de compatibilité.'],
}
SOLO = {
    'quiz': ['Réponds à 10 questions sur le Sénégal et la culture générale.',
             'Tu as 15 secondes par question.',
             'Chaque bonne réponse donne 1 point.'],
    'vf': ['Une phrase s’affiche : est-ce vrai ou faux ?',
           'Tu as 15 secondes pour répondre.',
           'Il y a 10 phrases. Chaque bonne réponse donne 1 point.'],
    'memory': ['Les cartes sont cachées. Touche deux cartes pour les retourner.',
               'Si elles sont pareilles, elles restent ouvertes. Sinon, retiens leur place.',
               'Trouve toutes les paires avant la fin du temps.'],
    'mots': ['Des mots sont cachés dans les lettres.',
             'Glisse le doigt sur un mot, ou touche sa première puis sa dernière lettre.',
             'Trouve tous les mots de la liste, le plus vite possible.'],
}


def poser(d):
    """Affiche l'annonce avant le début de la partie."""
    d['annonce'] = {'prets': []}


def jouer(d, role, coup, t):
    """La partie commence, chronos compris, seulement quand tout le monde a cliqué."""
    prets = d['annonce']['prets']
    if coup.get('type') != 'pret' or role in prets:
        return False
    prets.append(role)
    if len(prets) == len(d['joueurs']):
        del d['annonce']
        for horloge in ('debut', 'debut_tour'):
            if horloge in d:
                d[horloge] = t
    return True


def _temps(secondes):
    minutes, reste = divmod(secondes, 60)
    if not minutes:
        return f'{reste} secondes'
    return f'{minutes} min {reste}' if reste else f'{minutes} minute{"s" if minutes > 1 else ""}'


def vue(d, role):
    prets, solo = d['annonce']['prets'], len(d['joueurs']) == 1
    regles = (SOLO if solo else DUO)[d['moteur']]
    if d['moteur'] == 'memory' and d.get('duree'):
        regles = [*regles, f'Tu as {_temps(d["duree"])}. Le temps part quand tu cliques sur « J’ai compris ».']
    return {'moteur': d['moteur'], 'phase': 'annonce', 'solo': solo, 'niveau': d.get('niveau'),
            'regles': regles,
            'pret': role in prets, 'autre_pret': any(r != role for r in prets)}
