"""Modèles comptes utilisateurs Jokkoo."""
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone


class Utilisateur(AbstractUser):
    """Utilisateur Jokkoo (inscrit ou métadonnées liées à un invité)."""

    pseudonyme = models.CharField('Pseudonyme', max_length=50, unique=True)
    is_guest = models.BooleanField('Invité anonyme', default=False)
    # Compte donné tout seul au téléphone : un pseudo, sans mail ni mot de passe
    sans_mail = models.BooleanField('Sans mail', default=False)
    is_suspended = models.BooleanField('Suspendu', default=False)
    suspension_reason = models.TextField('Motif de suspension', blank=True)
    suspension_until = models.DateTimeField('Suspendu jusqu\'au', null=True, blank=True)
    localite = models.ForeignKey(
        'matching.Localite',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='utilisateurs',
        verbose_name='Localité',
    )
    date_inscription = models.DateTimeField('Date d\'inscription', auto_now_add=True)

    class Meta:
        verbose_name = 'Utilisateur'
        verbose_name_plural = 'Utilisateurs'
        ordering = ['-date_inscription']

    def __str__(self):
        return self.pseudonyme or self.username

    def get_display_name(self):
        """Nom affiché publiquement (jamais l'email)."""
        return self.pseudonyme or 'Anonyme'

    @property
    def est_premium(self):
        """True si un abonnement Premium est encore valide."""
        if self.is_guest:
            return False
        if self.is_superuser:  # l'admin gère le site : tout est ouvert, sans abonnement
            return True
        return self.abonnements.filter(
            est_actif=True,
            date_fin__gte=timezone.now(),
        ).exists()

    @property
    def premium_fini_depuis_peu(self):
        """Son Premium s'est arrêté il y a moins d'un jour : on lui propose de le reprendre."""
        t = timezone.now()
        return self.abonnements.filter(
            est_actif=True, date_fin__lt=t, date_fin__gte=t - timezone.timedelta(days=1)).exists()

    def est_suspendu_actif(self):
        """Vérifie si la suspension est encore en cours."""
        if not self.is_suspended:
            return False
        if self.suspension_until and self.suspension_until < timezone.now():
            self.is_suspended = False
            self.save(update_fields=['is_suspended'])
            return False
        return True
