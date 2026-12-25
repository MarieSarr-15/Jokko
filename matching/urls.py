from django.urls import path

from . import views

app_name = 'matching'

urlpatterns = [
    path('chercher/', views.chercher_inconnu, name='chercher'),
    path('annuler/', views.annuler_recherche, name='annuler'),
    path('statut/', views.statut_recherche, name='statut'),
]
