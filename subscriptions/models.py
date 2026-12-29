"""Modèles abonnements Premium."""
from django.conf import settings
from django.db import models
from django.utils import timezone


class Abonnement(models.Model):
    """Abonnement Premium Jokkoo (un jour, une semaine ou un mois)."""

    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='abonnements',
    )
    date_debut = models.DateTimeField('Début')
    date_fin = models.DateTimeField('Fin')
    est_actif = models.BooleanField('Actif', default=True)
    montant = models.PositiveIntegerField('Montant (FCFA)', default=500)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Abonnement'
        verbose_name_plural = 'Abonnements'
        ordering = ['-date_fin']

    def __str__(self):
        return f'Premium {self.utilisateur} jusqu\'au {self.date_fin:%d/%m/%Y}'

    def is_valide(self):
        return self.est_actif and self.date_fin >= timezone.now()

    def jours_restants(self):
        if not self.is_valide():
            return 0
        delta = self.date_fin - timezone.now()
        return max(0, delta.days)
