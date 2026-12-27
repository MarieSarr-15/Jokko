from django.urls import path

from . import views

app_name = 'mystere'

urlpatterns = [
    path('', views.page, name='page'),
    path('etat/', views.etat, name='etat'),
    path('envoyer/', views.envoyer, name='envoyer'),
    path('<int:pk>/<str:action>/', views.agir, name='agir'),
]
