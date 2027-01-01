"""Amis : une discussion gardée, quand les deux ont dit oui."""
from django.conf import settings
from django.db import models


class Amitie(models.Model):
    """Demande d'ami. L'autre personne est celle qui partage la discussion."""

    STATUT_CHOICES = [
        ('demande', 'Attend une réponse'),
        ('refusee', 'Refusée'),
        ('acceptee', 'Amis'),
        ('finie', 'Terminée'),
    ]

    discussion = models.OneToOneField('chat.Discussion', on_delete=models.CASCADE, related_name='amitie')
    demandeur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='amities_demandees')
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='demande', db_index=True)
    # Le demandeur a-t-il vu que sa demande est acceptée ?
    reponse_vue = models.BooleanField(default=True)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Amitié'
        verbose_name_plural = 'Amitiés'
        ordering = ['-id']

    def __str__(self):
        return f'Amitié #{self.pk} ({self.statut})'


class Appareil(models.Model):
    """Un téléphone qui a autorisé les notifications."""

    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='appareils')
    endpoint = models.CharField(max_length=1000, unique=True)
    p256dh = models.CharField(max_length=200)
    auth = models.CharField(max_length=50)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Appareil'
        verbose_name_plural = 'Appareils'

    def __str__(self):
        return f'Appareil #{self.pk}'
