from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Utilisateur


@admin.register(Utilisateur)
class UtilisateurAdmin(UserAdmin):
    list_display = ('pseudonyme', 'email', 'sans_mail', 'is_suspended', 'date_inscription', 'is_staff')
    list_filter = ('is_suspended', 'sans_mail', 'is_staff', 'is_active')
    search_fields = ('pseudonyme', 'email', 'username')
    ordering = ('-date_inscription',)
    fieldsets = UserAdmin.fieldsets + (
        ('Jokkoo', {
            'fields': ('pseudonyme', 'is_guest', 'is_suspended', 'suspension_reason',
                       'suspension_until', 'localite'),
        }),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Jokkoo', {'fields': ('pseudonyme', 'email')}),
    )
