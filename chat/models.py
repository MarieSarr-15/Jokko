"""Modèles discussions et messages anonymes."""
from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.db import models

from . import cadeaux


def stockage_audio():
    """Dossier privé : les audios passent par une vue qui vérifie les participants."""
    return FileSystemStorage(location=settings.AUDIO_ROOT)


class Discussion(models.Model):
    """Discussion privée entre deux personnes (inscrits ou invités)."""

    STATUT_CHOICES = [
        ('active', 'Active'),
        ('terminee', 'Terminée'),
    ]
    TYPE_CHOICES = [
        ('global', 'Matching global'),
        ('localite', 'Par localité'),
        ('mystere', 'Message mystère'),
        ('ami', 'Entre amis'),
    ]

    participant1_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='discussions_p1',
    )
    participant2_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='discussions_p2',
    )
    participant1_guest = models.CharField(max_length=64, blank=True)
    participant2_guest = models.CharField(max_length=64, blank=True)
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='active')
    type_match = models.CharField(max_length=20, choices=TYPE_CHOICES, default='global')
    localite = models.ForeignKey(
        'matching.Localite', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='discussions',
    )
    # Entre amis : dernier message lu par chacun
    vu_p1 = models.PositiveBigIntegerField(default=0)
    vu_p2 = models.PositiveBigIntegerField(default=0)
    cree_le = models.DateTimeField(auto_now_add=True)
    terminee_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = 'Discussion'
        verbose_name_plural = 'Discussions'
        ordering = ['-cree_le']

    def __str__(self):
        return f'Discussion #{self.pk} ({self.statut})'

    def est_participant(self, user=None, guest_id=''):
        """Vérifie si l'utilisateur/invité appartient à la discussion."""
        if user and user.is_authenticated and not getattr(user, 'is_guest', False):
            return user in (self.participant1_user, self.participant2_user)
        if guest_id:
            return guest_id in (self.participant1_guest, self.participant2_guest)
        return False

    def get_autre(self, user=None, guest_id=''):
        """Retourne (autre_user, autre_guest_id)."""
        if user and user.is_authenticated and not getattr(user, 'is_guest', False):
            if self.participant1_user_id == user.id:
                return self.participant2_user, self.participant2_guest
            return self.participant1_user, self.participant1_guest
        if guest_id == self.participant1_guest:
            return self.participant2_user, self.participant2_guest
        if guest_id == self.participant2_guest:
            return self.participant1_user, self.participant1_guest
        return None, ''

    def label_participant(self, user=None, guest_id=''):
        if user:
            return user.get_display_name()
        if guest_id:
            return f'Invité-{guest_id[:6]}'
        return 'Inconnu'


class Message(models.Model):
    """Message dans une discussion."""

    TYPE_CHOICES = [
        ('texte', 'Texte'),
        ('systeme', 'Système'),
        ('jeu', 'Jeu'),
        ('audio', 'Audio'),
        ('cadeau', 'Cadeau'),
    ]

    discussion = models.ForeignKey(Discussion, on_delete=models.CASCADE, related_name='messages')
    auteur_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='messages',
    )
    auteur_guest = models.CharField(max_length=64, blank=True)
    contenu = models.TextField('Contenu')
    type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='texte')
    audio = models.FileField('Audio', storage=stockage_audio, blank=True)
    # Donnée par le navigateur : un message renvoyé après une coupure n'est pas écrit deux fois
    cle = models.CharField(max_length=40, blank=True)
    est_supprime = models.BooleanField('Supprimé', default=False)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Message'
        verbose_name_plural = 'Messages'
        ordering = ['cree_le']

    def __str__(self):
        return f'Msg #{self.pk} — {self.contenu[:40]}'

    @property
    def cadeau(self):
        return cadeaux.decrire(self.contenu) if self.type == 'cadeau' else None

    def auteur_affiche(self):
        if self.type == 'systeme':
            return 'Jokkoo'
        if self.auteur_user:
            return self.auteur_user.get_display_name()
        if self.auteur_guest:
            return f'Invité-{self.auteur_guest[:6]}'
        return 'Anonyme'
