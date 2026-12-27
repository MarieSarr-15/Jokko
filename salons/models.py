"""Salons de discussion : des groupes anonymes par thème."""
from django.conf import settings
from django.db import models


class Participant(models.Model):
    """Numéro d'une personne dans un salon : « Inconnu 3 ». Son pseudo n'est jamais montré."""

    salon = models.CharField(max_length=30)
    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='salons')
    numero = models.PositiveIntegerField()

    class Meta:
        verbose_name = 'Participant'
        verbose_name_plural = 'Participants'
        constraints = [
            models.UniqueConstraint(fields=['salon', 'utilisateur'], name='salon_une_place'),
            models.UniqueConstraint(fields=['salon', 'numero'], name='salon_un_numero'),
        ]

    def __str__(self):
        return f'{self.salon} — Inconnu {self.numero}'


class MessageSalon(models.Model):
    auteur = models.ForeignKey(Participant, on_delete=models.CASCADE, related_name='messages')
    salon = models.CharField(max_length=30)
    contenu = models.CharField(max_length=500)
    est_supprime = models.BooleanField('Supprimé', default=False)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Message de salon'
        verbose_name_plural = 'Messages de salon'
        ordering = ['id']
        indexes = [models.Index(fields=['salon', 'id'], name='salon_recents')]

    def __str__(self):
        return self.contenu[:40]
