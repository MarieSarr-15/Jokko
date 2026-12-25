from django.contrib import admin

from .models import Paiement
from .services import PaiementService


@admin.register(Paiement)
class PaiementAdmin(admin.ModelAdmin):
    list_display = ('reference', 'utilisateur', 'montant', 'methode', 'statut', 'cree_le')
    list_filter = ('statut', 'methode')
    search_fields = ('reference', 'utilisateur__pseudonyme', 'transaction_id')
    actions = ['confirmer_paiements']

    @admin.action(description='Confirmer et activer Premium')
    def confirmer_paiements(self, request, queryset):
        for p in queryset.filter(statut='en_attente'):
            PaiementService.confirmer(p)
