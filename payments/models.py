"""Modèles paiements Wave / Orange Money (mock + prêt prod)."""
import uuid

from django.conf import settings
from django.db import models


class Paiement(models.Model):
    """Paiement pour activer Premium."""

    METHODE_CHOICES = [
        ('wave', 'Wave'),
        ('orange_money', 'Orange Money'),
        ('mock', 'Simulation'),
    ]
    STATUT_CHOICES = [
        ('en_attente', 'En attente'),
        ('confirme', 'Confirmé'),
        ('echoue', 'Échoué'),
        ('expire', 'Expiré'),
    ]

    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='paiements',
    )
    montant = models.PositiveIntegerField('Montant (FCFA)', default=500)
    methode = models.CharField(max_length=30, choices=METHODE_CHOICES, default='mock')
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='en_attente')
    reference = models.CharField(max_length=64, unique=True, editable=False)
    transaction_id = models.CharField(max_length=128, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    abonnement = models.ForeignKey(
        'subscriptions.Abonnement',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='paiements',
    )
    cree_le = models.DateTimeField(auto_now_add=True)
    confirme_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = 'Paiement'
        verbose_name_plural = 'Paiements'
        ordering = ['-cree_le']

    def __str__(self):
        return f'{self.reference} — {self.montant} FCFA ({self.get_statut_display()})'

    @property
    def offre(self):
        # Les demandes d'avant le choix étaient toutes pour un mois
        return settings.PREMIUM_OFFRES.get(self.metadata.get('offre')) or settings.PREMIUM_OFFRES['mois']

    def save(self, *args, **kwargs):
        if not self.reference:
            self.reference = f'JKO-{uuid.uuid4().hex[:12].upper()}'
        super().save(*args, **kwargs)
