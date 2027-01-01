"""Qui a une discussion ouverte, et qui la regarde vraiment (écran allumé, page devant).

Gardé en mémoire : le site tourne sur un seul serveur.
"""
import threading
from collections import Counter

_ouvertes, _regardees = Counter(), Counter()
_verrou = threading.Lock()


def _cle(discussion_id, user_id):
    return str(discussion_id), user_id   # l'adresse donne du texte, la base un nombre


def _changer(compte, cle, plus):
    with _verrou:
        compte[cle] += 1 if plus else -1
        if compte[cle] <= 0:
            del compte[cle]


def ouvrir(discussion_id, user_id, plus=True):
    _changer(_ouvertes, _cle(discussion_id, user_id), plus)


def regarder(discussion_id, user_id, plus=True):
    _changer(_regardees, _cle(discussion_id, user_id), plus)


def ouverte(discussion_id, user_id):
    return _ouvertes[_cle(discussion_id, user_id)] > 0


def regardee(discussion_id, user_id):
    return _regardees[_cle(discussion_id, user_id)] > 0
