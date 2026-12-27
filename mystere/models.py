"""Messages mystère : un message anonyme part au hasard vers un inconnu."""
from django.conf import settings
from django.db import models


class MessageMystere(models.Model):
    STATUT_CHOICES = [
        ('attente', 'Attend un inconnu'),
        ('recu', 'Chez un inconnu'),
        ('repondu', 'A reçu une réponse'),
        ('discussion', 'Discussion ouverte'),
        ('fini', 'Terminé'),
        ('retire', 'Retiré'),
    ]

    auteur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='mysteres_envoyes')
    contenu = models.CharField(max_length=300)
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='attente', db_index=True)
    destinataire = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='mysteres_recus')
    recu_le = models.DateTimeField(null=True, blank=True)
    # Ceux qui l'ont déjà eu : il ne revient jamais chez eux
    passes = models.ManyToManyField(settings.AUTH_USER_MODEL, blank=True, related_name='+')
    reponse = models.CharField(max_length=300, blank=True)
    repondu_le = models.DateTimeField(null=True, blank=True)
    # La discussion s'ouvre seulement quand les deux ont dit oui
    auteur_ok = models.BooleanField(default=False)
    destinataire_ok = models.BooleanField(default=False)
    # Celui des deux qui a du nouveau et ne l'a pas encore vu
    a_prevenir = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    discussion = models.ForeignKey(
        'chat.Discussion', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Message mystère'
        verbose_name_plural = 'Messages mystère'
        ordering = ['-id']

    def __str__(self):
        return self.contenu[:40]
