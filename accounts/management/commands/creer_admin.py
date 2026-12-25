"""Crée le compte admin au premier démarrage en ligne (ADMIN_EMAIL et ADMIN_MOT_DE_PASSE)."""
import os

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand

from accounts.models import Utilisateur


class Command(BaseCommand):
    help = 'Crée le compte admin s’il n’y en a pas encore. Ne change jamais un compte existant.'

    def handle(self, *args, **options):
        if Utilisateur.objects.filter(is_superuser=True).exists():
            return
        email = os.getenv('ADMIN_EMAIL', '').strip().lower()
        mot_de_passe = os.getenv('ADMIN_MOT_DE_PASSE', '')
        if not email or not mot_de_passe:
            self.stdout.write('ATTENTION : pas de compte admin. Remplis ADMIN_EMAIL et ADMIN_MOT_DE_PASSE.')
            return
        try:
            validate_password(mot_de_passe)
        except ValidationError as e:
            self.stdout.write('ATTENTION : compte admin non créé. ' + ' '.join(e.messages))
            return
        Utilisateur.objects.create_superuser(
            'admin', email=email, password=mot_de_passe, pseudonyme='AdminJokkoo')
        self.stdout.write('Compte admin créé.')
