"""Qui peut écrire : un membre connecté et non bloqué par l'admin."""


class Refus(Exception):
    """Action refusée. `premium` ou `connexion` disent ce qui lèverait le blocage."""

    def __init__(self, message, premium=False, connexion=False):
        super().__init__(message)
        self.message, self.premium, self.connexion = message, premium, connexion


def membre(user):
    return user if user and user.is_authenticated and not user.is_guest else None


def exiger_membre(user):
    if not membre(user):
        raise Refus('Connecte-toi pour écrire. C’est gratuit.', connexion=True)
    # Relu dans la base : la page est peut-être ouverte depuis avant le blocage
    user.refresh_from_db(fields=['is_suspended', 'suspension_until'])
    if user.est_suspendu_actif():
        raise Refus('Ton compte est bloqué : tu ne peux plus écrire.')
    return user
