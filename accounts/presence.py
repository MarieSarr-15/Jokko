"""Qui est en ligne ? Chaque page ouverte envoie un petit signal.

Gardé en mémoire seulement : rien n'est enregistré, et l'admin ne voit que des nombres.
Le site tourne sur un seul serveur ; avec plusieurs, il faudrait un stockage partagé.
"""
import threading
import time

LIEUX = ('discussion', 'recherche', 'jeu', 'salon')
EXPIRE = 90   # secondes sans signal (un onglet caché n'envoie qu'un signal par minute)

_vus = {}     # clé de la personne : (dernier signal, membre avec mail ?, lieu)
_verrou = threading.Lock()


def _nettoyer(t):
    for cle in [c for c, (vu, _, _) in _vus.items() if t - vu > EXPIRE]:
        del _vus[cle]


def signaler(user_id, guest_id, lieu, maintenant=None, avec_mail=True):
    t = time.monotonic() if maintenant is None else maintenant
    with _verrou:
        if user_id:
            _vus.pop(f'g{guest_id}', None)   # vient de se connecter : une seule personne
        _vus[f'u{user_id}' if user_id else f'g{guest_id}'] = (t, bool(user_id) and avec_mail, lieu if lieu in LIEUX else '')
        if len(_vus) % 500 == 0:
            _nettoyer(t)


def compter(maintenant=None):
    t = time.monotonic() if maintenant is None else maintenant
    with _verrou:
        _nettoyer(t)
        vus = list(_vus.values())
    membres = sum(m for _, m, _ in vus)
    return {'total': len(vus), 'membres': membres, 'inconnus': len(vus) - membres,
            **{lieu: sum(x == lieu for _, _, x in vus) for lieu in LIEUX}}
