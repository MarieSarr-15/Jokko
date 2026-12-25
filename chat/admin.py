from django.contrib import admin

from .models import Discussion, Message


class MessageInline(admin.TabularInline):
    model = Message
    extra = 0
    readonly_fields = ('auteur_user', 'auteur_guest', 'contenu', 'type', 'cree_le')


@admin.register(Discussion)
class DiscussionAdmin(admin.ModelAdmin):
    list_display = ('id', 'statut', 'type_match', 'localite', 'cree_le', 'terminee_le')
    list_filter = ('statut', 'type_match')
    inlines = [MessageInline]


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ('id', 'discussion', 'auteur_affiche', 'type', 'est_supprime', 'cree_le')
    list_filter = ('type', 'est_supprime')
    actions = ['marquer_supprime']

    @admin.action(description='Supprimer les messages sélectionnés')
    def marquer_supprime(self, request, queryset):
        queryset.update(est_supprime=True)
