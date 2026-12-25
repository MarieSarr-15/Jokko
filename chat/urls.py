from django.urls import path

from . import views

app_name = 'chat'

urlpatterns = [
    path('<int:discussion_id>/', views.salle, name='salle'),
    path('<int:discussion_id>/quitter/', views.quitter, name='quitter'),
    path('<int:discussion_id>/suivant/', views.suivant, name='suivant'),
    path('<int:discussion_id>/audio/', views.envoyer_audio, name='envoyer_audio'),
    path('audio/<int:message_id>/', views.ecouter_audio, name='ecouter_audio'),
]
