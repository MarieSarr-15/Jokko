"""Pseudos anonymes donnés par le site : une lettre et des chiffres (X15)."""
import random

from .models import Utilisateur

LETTRES = 'ABCDEFGHJKLMNPQRSTUVWXYZ'  # sans I ni O, confondus avec 1 et 0


def nouveau_pseudo():
    """Pseudo libre. Les chiffres s'allongent quand les courts sont presque tous pris."""
    chiffres = 2
    while True:
        for _ in range(10):
            pseudo = f'{random.choice(LETTRES)}{random.randint(10 ** (chiffres - 1), 10 ** chiffres - 1)}'
            if not Utilisateur.objects.filter(pseudonyme__iexact=pseudo).exists():
                return pseudo
        chiffres += 1
