"""Modèles jeux interactifs à deux."""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class Jeu(models.Model):
    """Jeu disponible sur Jokkoo."""

    MODE_CHOICES = [('duo', 'À deux'), ('solo', 'Seul')]
    MOTEUR_CHOICES = [
        ('quiz', 'Quiz'),
        ('vf', 'Vrai ou faux'),
        ('calcul', 'Calcul rapide'),
        ('morpion', 'Morpion'),
        ('pfc', 'Pierre, feuille, ciseaux'),
        ('aov', 'Action ou vérité'),
        ('preferes', 'Tu préfères'),
        ('compat', 'Compatibilité'),
        ('memory', 'Memory'),
        ('mots', 'Mots mêlés'),
    ]

    nom = models.CharField('Nom', max_length=100)
    slug = models.SlugField(unique=True)
    description = models.TextField('Description', blank=True)
    icone = models.CharField('Icône', max_length=50, default='🎮')
    is_premium = models.BooleanField('Réservé Premium', default=False)
    est_actif = models.BooleanField('Actif', default=True)
    ordre = models.PositiveIntegerField('Ordre', default=0)
    mode = models.CharField('Mode', max_length=10, choices=MODE_CHOICES, default='duo')
    moteur = models.CharField('Moteur', max_length=20, choices=MOTEUR_CHOICES, blank=True)
    limite_jour = models.PositiveIntegerField(
        'Parties gratuites par jour', null=True, blank=True, help_text='Vide = illimité',
    )

    class Meta:
        verbose_name = 'Jeu'
        verbose_name_plural = 'Jeux'
        ordering = ['ordre', 'nom']

    def __str__(self):
        premium = ' ★' if self.is_premium else ''
        return f'{self.nom}{premium}'


class QuestionJeu(models.Model):
    """Question / prompt d'un jeu."""

    TYPE_CHOICES = [
        ('choix', 'Choix multiple'),
        ('texte', 'Réponse libre'),
        ('vrai_faux', 'Vrai ou faux'),
        ('action_verite', 'Action ou vérité'),
        ('preference', 'Tu préfères'),
        ('action', 'Action'),
        ('verite', 'Vérité'),
    ]

    jeu = models.ForeignKey(Jeu, on_delete=models.CASCADE, related_name='questions')
    texte = models.TextField('Texte')
    options = models.JSONField('Options', default=list, blank=True)
    type_question = models.CharField(max_length=30, choices=TYPE_CHOICES, default='texte')
    ordre = models.PositiveIntegerField(default=0)
    est_actif = models.BooleanField(default=True)
    bonne_reponse = models.CharField(
        'Bonne réponse', max_length=200, blank=True,
        help_text='Doit être identique à une des options',
    )
    explication = models.TextField('Explication', blank=True)
    theme = models.CharField('Thème', max_length=50, blank=True)
    relue = models.BooleanField('Relue', default=False)
    cle = models.CharField(max_length=32, blank=True, editable=False, db_index=True)

    class Meta:
        verbose_name = 'Question de jeu'
        verbose_name_plural = 'Questions de jeux'
        ordering = ['ordre', 'id']

    def __str__(self):
        return f'{self.jeu.nom}: {self.texte[:50]}'

    def clean(self):
        if self.bonne_reponse and self.bonne_reponse not in (self.options or []):
            raise ValidationError({'bonne_reponse': 'La bonne réponse doit être une des options.'})


class Partie(models.Model):
    """Partie de jeu lancée dans une discussion."""

    STATUT_CHOICES = [
        ('invitation', 'Invitation'),
        ('en_cours', 'En cours'),
        ('terminee', 'Terminée'),
        ('refusee', 'Refusée'),
    ]

    discussion = models.ForeignKey('chat.Discussion', on_delete=models.CASCADE, related_name='parties')
    jeu = models.ForeignKey(Jeu, on_delete=models.CASCADE, related_name='parties')
    lanceur_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='parties_lancees',
    )
    lanceur_guest = models.CharField(max_length=64, blank=True)
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='invitation')
    score_p1 = models.IntegerField(default=0)
    score_p2 = models.IntegerField(default=0)
    question_courante = models.ForeignKey(
        QuestionJeu, on_delete=models.SET_NULL, null=True, blank=True, related_name='+',
    )
    index_question = models.PositiveIntegerField(default=0)
    donnees = models.JSONField(default=dict, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    terminee_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = 'Partie'
        verbose_name_plural = 'Parties'
        ordering = ['-cree_le']

    def __str__(self):
        return f'{self.jeu.nom} — discussion #{self.discussion_id} ({self.statut})'


class ReponsePartie(models.Model):
    """Réponse d'un joueur à une question."""

    partie = models.ForeignKey(Partie, on_delete=models.CASCADE, related_name='reponses')
    question = models.ForeignKey(QuestionJeu, on_delete=models.CASCADE, related_name='reponses')
    joueur_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='reponses_jeux',
    )
    joueur_guest = models.CharField(max_length=64, blank=True)
    reponse = models.TextField('Réponse')
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Réponse de partie'
        verbose_name_plural = 'Réponses de parties'
        ordering = ['cree_le']

    def __str__(self):
        return f'Réponse partie #{self.partie_id}'


class PartieSolo(models.Model):
    """Partie jouée seul, par un inscrit ou un invité."""

    STATUT_CHOICES = [('en_cours', 'En cours'), ('terminee', 'Terminée')]

    jeu = models.ForeignKey(Jeu, on_delete=models.CASCADE, related_name='parties_solo')
    joueur_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        null=True, blank=True, related_name='parties_solo',
    )
    joueur_guest = models.CharField(max_length=64, blank=True, db_index=True)
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='en_cours')
    score = models.IntegerField(default=0)
    donnees = models.JSONField(default=dict, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    terminee_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = 'Partie solo'
        verbose_name_plural = 'Parties solo'
        ordering = ['-cree_le']

    def __str__(self):
        return f'{self.jeu.nom} solo #{self.pk} ({self.statut})'
