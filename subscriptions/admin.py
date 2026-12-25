from django.contrib import admin

from .models import Abonnement


@admin.register(Abonnement)
class AbonnementAdmin(admin.ModelAdmin):
    list_display = ('utilisateur', 'date_debut', 'date_fin', 'est_actif', 'montant')
    list_filter = ('est_actif',)
    search_fields = ('utilisateur__pseudonyme',)
