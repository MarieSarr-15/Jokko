"""Modèles signalements, blocages et sanctions."""
from django.conf import settings
from django.db import models


class Signalement(models.Model):
    """Signalement d'un comportement inapproprié."""

    MOTIF_CHOICES = [
        ('insultes', 'Insultes'),
        ('arnaque', 'Arnaque'),
        ('harcelement', 'Harcèlement'),
        ('contenu_inapproprie', 'Contenu inapproprié'),
        ('spam', 'Spam'),
        ('usurpation', 'Usurpation'),
        ('autre', 'Autre'),
    ]
    STATUT_CHOICES = [
        ('nouveau', 'Nouveau'),
        ('traite', 'Traité'),
        ('rejete', 'Rejeté'),
    ]

    signaleur_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='signalements_emis',
    )
    signaleur_guest = models.CharField(max_length=64, blank=True)
    signale_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='signalements_recus',
    )
    signale_guest = models.CharField(max_length=64, blank=True)
    discussion = models.ForeignKey(
        'chat.Discussion', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='signalements',
    )
    message_salon = models.ForeignKey(
        'salons.MessageSalon', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='signalements',
    )
    message_mystere = models.ForeignKey(
        'mystere.MessageMystere', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='signalements',
    )
    motif = models.CharField(max_length=40, choices=MOTIF_CHOICES, default='autre')
    description = models.TextField('Description', blank=True)
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='nouveau')
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Signalement'
        verbose_name_plural = 'Signalements'
        ordering = ['-cree_le']

    def __str__(self):
        return f'Signalement #{self.pk} — {self.get_motif_display()}'


class Blocage(models.Model):
    """Blocage d'un utilisateur / invité."""

    bloqueur_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        null=True, blank=True, related_name='blocages_emis',
    )
    bloqueur_guest = models.CharField(max_length=64, blank=True, db_index=True)
    bloque_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        null=True, blank=True, related_name='blocages_recus',
    )
    bloque_guest = models.CharField(max_length=64, blank=True, db_index=True)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Blocage'
        verbose_name_plural = 'Blocages'
        ordering = ['-cree_le']

    def __str__(self):
        return f'Blocage #{self.pk}'


class Suggestion(models.Model):
    """Idée ou problème écrit sur l'accueil. L'admin le lit sans savoir qui l'a écrit."""

    contenu = models.CharField(max_length=500)
    # Pour limiter les envois et rendre la réponse à la bonne personne : jamais montré à l'admin
    session = models.CharField(max_length=64, db_index=True)
    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    reponse = models.CharField(max_length=1000, blank=True)
    reponse_vue = models.BooleanField(default=False)
    lu = models.BooleanField(default=False)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Suggestion'
        verbose_name_plural = 'Suggestions'
        ordering = ['-id']

    def __str__(self):
        return self.contenu[:40]
