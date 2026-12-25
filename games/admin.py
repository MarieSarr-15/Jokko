from django.contrib import admin

from .models import Jeu, Partie, PartieSolo, QuestionJeu


@admin.register(Jeu)
class JeuAdmin(admin.ModelAdmin):
    list_display = ('nom', 'mode', 'is_premium', 'limite_jour', 'est_actif', 'ordre')
    list_filter = ('mode', 'is_premium', 'est_actif')
    prepopulated_fields = {'slug': ('nom',)}


@admin.register(QuestionJeu)
class QuestionJeuAdmin(admin.ModelAdmin):
    list_display = ('texte', 'bonne_reponse', 'explication', 'jeu', 'theme', 'relue', 'est_actif')
    list_editable = ('relue', 'est_actif')
    list_filter = ('relue', 'est_actif', 'jeu', 'theme')
    search_fields = ('texte', 'bonne_reponse', 'explication')
    list_per_page = 50


@admin.register(Partie)
class PartieAdmin(admin.ModelAdmin):
    list_display = ('id', 'jeu', 'discussion', 'statut', 'score_p1', 'score_p2', 'cree_le')
    list_filter = ('statut', 'jeu')


@admin.register(PartieSolo)
class PartieSoloAdmin(admin.ModelAdmin):
    list_display = ('id', 'jeu', 'joueur_user', 'score', 'statut', 'cree_le')
    list_filter = ('statut', 'jeu')
