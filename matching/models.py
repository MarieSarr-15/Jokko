"""Modèles matching et localités du Sénégal."""
from django.conf import settings
from django.db import models


class Region(models.Model):
    """Région du Sénégal."""

    nom = models.CharField('Nom', max_length=100, unique=True)
    ordre = models.PositiveIntegerField('Ordre', default=0)

    class Meta:
        verbose_name = 'Région'
        verbose_name_plural = 'Régions'
        ordering = ['ordre', 'nom']

    def __str__(self):
        return self.nom


class Ville(models.Model):
    """Ville rattachée à une région."""

    nom = models.CharField('Nom', max_length=100)
    region = models.ForeignKey(Region, on_delete=models.CASCADE, related_name='villes')

    class Meta:
        verbose_name = 'Ville'
        verbose_name_plural = 'Villes'
        ordering = ['nom']
        unique_together = [('nom', 'region')]

    def __str__(self):
        return f'{self.nom} ({self.region.nom})'


class Localite(models.Model):
    """Commune / localité pour les rencontres Premium."""

    nom = models.CharField('Nom', max_length=100)
    ville = models.ForeignKey(Ville, on_delete=models.CASCADE, related_name='localites')

    class Meta:
        verbose_name = 'Localité'
        verbose_name_plural = 'Localités'
        ordering = ['nom']
        unique_together = [('nom', 'ville')]

    def __str__(self):
        return f'{self.nom}, {self.ville.nom}'

    @property
    def chemin_complet(self):
        return f'{self.ville.region.nom} → {self.ville.nom} → {self.nom}'


class FileAttente(models.Model):
    """File d'attente pour trouver un inconnu."""

    STATUT_CHOICES = [
        ('en_attente', 'En attente'),
        ('matched', 'Mis en relation'),
        ('annule', 'Annulé'),
    ]

    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='files_attente',
    )
    session_guest_id = models.CharField('ID invité', max_length=64, blank=True, db_index=True)
    localite = models.ForeignKey(
        Localite,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='files_attente',
        help_text='Vide = matching global',
    )
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='en_attente')
    discussion = models.ForeignKey(
        'chat.Discussion',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='files_origine',
    )
    cree_le = models.DateTimeField(auto_now_add=True)
    mis_a_jour_le = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'File d\'attente'
        verbose_name_plural = 'Files d\'attente'
        ordering = ['cree_le']

    def __str__(self):
        qui = self.utilisateur or self.session_guest_id or '?'
        return f'Attente {qui} ({self.statut})'
