from django.urls import path

from . import views

app_name = 'games'

urlpatterns = [
    path('', views.liste_jeux, name='liste'),
    path('seul/<slug:slug>/', views.commencer_solo, name='commencer_solo'),
    path('partie/<int:partie_id>/', views.partie_solo, name='partie_solo'),
    path('partie/<int:partie_id>/coup/', views.coup_solo, name='coup_solo'),
]
