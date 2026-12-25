from django.contrib import admin

from .models import Blocage, Signalement


@admin.register(Signalement)
class SignalementAdmin(admin.ModelAdmin):
    list_display = ('id', 'motif', 'statut', 'signale_user', 'discussion', 'cree_le')
    list_filter = ('statut', 'motif')
    actions = ['marquer_traite']

    @admin.action(description='Marquer comme traité')
    def marquer_traite(self, request, queryset):
        queryset.update(statut='traite')


@admin.register(Blocage)
class BlocageAdmin(admin.ModelAdmin):
    list_display = ('id', 'bloqueur_user', 'bloque_user', 'cree_le')
