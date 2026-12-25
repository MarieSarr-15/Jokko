from django.urls import path

from . import views

app_name = 'moderation'

urlpatterns = [
    path('signaler/<int:discussion_id>/', views.signaler, name='signaler'),
    path('bloquer/<int:discussion_id>/', views.bloquer, name='bloquer'),
]
