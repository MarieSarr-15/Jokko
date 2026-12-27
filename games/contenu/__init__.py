"""Catalogue des jeux et fabrication de leurs questions."""
import hashlib
import random

from .defis import ACTIONS, COMPATIBILITE, DILEMMES, VERITES
from . import faits as serie1, faits2 as serie2

# slug, nom, icône, moteur, mode, premium, description
JEUX = [
    ('quiz-duo', 'Quiz à deux', '🧠', 'quiz', 'duo', False,
     '10 questions, les mêmes pour vous deux. Le meilleur score gagne.'),
    ('vrai-ou-faux-duo', 'Vrai ou faux à deux', '✅', 'vf', 'duo', False,
     '10 affirmations, 7 secondes chacune. Le meilleur score gagne.'),
    ('calcul-rapide', 'Calcul rapide', '⚡', 'calcul', 'duo', False,
     '3 réponses, 5 secondes. Le plus rapide marque un point de plus.'),
    ('morpion', 'Morpion', '⭕', 'morpion', 'duo', False,
     '64 cases, 3 secondes par tour : trouve plus de ✕ que l’autre.'),
    ('pierre-feuille-ciseaux', 'Pierre, feuille, ciseaux', '✊', 'pfc', 'duo', False,
     'Trouve les 3 parmi plein d’emojis, avant l’autre, en 5 secondes.'),
    ('action-verite-duo', 'Action ou vérité', '🔥', 'aov', 'duo', False,
     'Chacun son tour : relève le défi ou réponds franchement.'),
    ('tu-preferes-duo', 'Tu préfères ?', '🤔', 'preferes', 'duo', False,
     '10 dilemmes, puis découvrez vos points communs.'),
    ('compatibilite-duo', 'Test de compatibilité', '💫', 'compat', 'duo', False,
     '10 questions, puis votre score de compatibilité en %.'),
    ('quiz-solo', 'Quiz', '🧠', 'quiz', 'solo', False,
     '10 questions sur le Sénégal et la culture générale, 15 secondes chacune.'),
    ('vrai-ou-faux-solo', 'Vrai ou faux', '✅', 'vf', 'solo', False,
     '10 affirmations : à toi de démêler le vrai du faux.'),
    ('memory', 'Memory', '🃏', 'memory', 'solo', False,
     'Retrouve toutes les paires avant la fin du temps.'),
    ('mots-meles', 'Mots mêlés', '🔎', 'mots', 'solo', False,
     'Trouve les mots cachés dans les lettres mélangées.'),
]


def _lignes(texte):
    return [l.strip() for l in texte.strip().splitlines() if l.strip()]


def faits(serie=serie1):
    """Liste de (thème, phrase à trou, bonne réponse, [3 mauvaises réponses])."""
    resultat = []
    for theme, modele, lignes in serie.TABLES:
        paires = [l.split('|') for l in _lignes(lignes)]
        for sujet, bonne in paires:
            autres = sorted({r for _, r in paires if r != bonne})
            fausses = random.Random(modele + sujet).sample(autres, 3)
            resultat.append((theme, modele.replace('{s}', sujet), bonne, fausses))
    for theme, lignes in serie.PHRASES.items():
        for ligne in _lignes(lignes):
            phrase, bonne, *fausses = ligne.split('|')
            resultat.append((theme, phrase, bonne, fausses))
    return resultat


def _quiz(liste):
    return [{
        'texte': phrase.replace('{}', '…'),
        'options': [bonne, *fausses],
        'bonne_reponse': bonne,
        'explication': phrase.replace('{}', bonne),
        'theme': theme,
        'type_question': 'choix',
    } for theme, phrase, bonne, fausses in liste]


def _vrai_faux(liste):
    sortie = []
    for i, (theme, phrase, bonne, fausses) in enumerate(liste):
        vrai = i % 2 == 0
        sortie.append({
            'texte': phrase.replace('{}', bonne if vrai else fausses[0]),
            'options': ['Vrai', 'Faux'],
            'bonne_reponse': 'Vrai' if vrai else 'Faux',
            'explication': phrase.replace('{}', bonne),
            'theme': theme,
            'type_question': 'vrai_faux',
        })
    return sortie


def _moities(serie):
    """600 faits coupés en deux moitiés sans rien en commun, dans un ordre mélangé mais stable."""
    tous = faits(serie)
    pairs, impairs = tous[0::2][:300], tous[1::2][:300]
    # Pour que vrai/faux ne suive pas l'ordre des tables
    random.Random('pairs').shuffle(pairs)
    random.Random('impairs').shuffle(impairs)
    return pairs, impairs


def questions():
    """{slug du jeu: [questions]}. Seul et à deux n'ont aucune question en commun."""
    # Chaque série est préparée à part : en ajouter une ne change pas les questions déjà installées
    (pairs, impairs), (pairs2, impairs2) = _moities(serie1), _moities(serie2)
    return {
        'quiz-solo': _quiz(pairs + pairs2),
        'quiz-duo': _quiz(impairs + impairs2),
        'vrai-ou-faux-solo': _vrai_faux(impairs + impairs2),
        'vrai-ou-faux-duo': _vrai_faux(pairs + pairs2),
        'action-verite-duo': [
            {'texte': t, 'options': [], 'type_question': genre}
            for genre, bloc in (('action', ACTIONS), ('verite', VERITES)) for t in _lignes(bloc)
        ],
        'tu-preferes-duo': [
            {'texte': 'Tu préfères…', 'options': l.split('|'), 'type_question': 'preference'}
            for l in _lignes(DILEMMES)
        ],
        'compatibilite-duo': [
            {'texte': l.split('|')[0], 'options': l.split('|')[1:], 'type_question': 'choix'}
            for l in _lignes(COMPATIBILITE)
        ],
    }


def cle(question):
    """Identifiant stable d'un texte fourni, même s'il est corrigé ensuite dans l'admin."""
    brut = question['texte'] + '|' + '|'.join(question['options']) + question['type_question']
    return hashlib.md5(brut.encode()).hexdigest()
