from django.urls import path

from . import views

app_name = 'amis'

urlpatterns = [
    path('', views.liste, name='liste'),
    path('etat/', views.etat, name='etat'),
    path('appareil/', views.appareil, name='appareil'),
    path('entrer/<str:cle>/', views.entrer, name='entrer'),
    path('<int:pk>/retirer/', views.retirer, name='retirer'),
    path('<int:pk>/<slug:action>/', views.agir, name='agir'),
]
