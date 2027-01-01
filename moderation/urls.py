from django.urls import path

from . import views

app_name = 'moderation'

urlpatterns = [
    path('signaler/<int:discussion_id>/', views.signaler, name='signaler'),
    path('suggestion/', views.suggerer, name='suggerer'),
    path('suggestion/reponses/', views.reponses, name='reponses'),
    path('suggestion/<int:pk>/repondre/', views.repondre_suggestion, name='repondre_suggestion'),
    path('suggestion/<int:pk>/lue/', views.suggestion_lue, name='suggestion_lue'),
    path('decider/<int:pk>/', views.decider, name='decider'),
    path('debloquer/<int:pk>/', views.debloquer, name='debloquer'),
    path('debloquer-inconnu/<int:pk>/', views.debloquer_sans_compte, name='debloquer_sans_compte'),
]
