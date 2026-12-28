from django.urls import path

from . import views

app_name = 'accounts'

urlpatterns = [
    path('inscription/', views.inscription, name='inscription'),
    path('connexion/', views.connexion, name='connexion'),
    path('deconnexion/', views.deconnexion, name='deconnexion'),
    path('profil/', views.profil, name='profil'),
    path('profil/mot-de-passe/', views.changer_mot_de_passe, name='mot_de_passe'),
    path('pseudo/', views.donner_pseudo, name='pseudo'),
    path('presence/', views.signaler_presence, name='presence'),
]
