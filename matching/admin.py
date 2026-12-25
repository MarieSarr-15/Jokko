from django.contrib import admin

from .models import FileAttente, Localite, Region, Ville


class VilleInline(admin.TabularInline):
    model = Ville
    extra = 0


class LocaliteInline(admin.TabularInline):
    model = Localite
    extra = 0


@admin.register(Region)
class RegionAdmin(admin.ModelAdmin):
    list_display = ('nom', 'ordre')
    inlines = [VilleInline]


@admin.register(Ville)
class VilleAdmin(admin.ModelAdmin):
    list_display = ('nom', 'region')
    list_filter = ('region',)
    inlines = [LocaliteInline]


@admin.register(Localite)
class LocaliteAdmin(admin.ModelAdmin):
    list_display = ('nom', 'ville', 'chemin_complet')
    list_filter = ('ville__region',)


@admin.register(FileAttente)
class FileAttenteAdmin(admin.ModelAdmin):
    list_display = ('id', 'utilisateur', 'session_guest_id', 'localite', 'statut', 'cree_le')
    list_filter = ('statut',)
