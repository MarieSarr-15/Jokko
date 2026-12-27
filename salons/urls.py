from django.urls import path

from . import views

app_name = 'salons'

urlpatterns = [
    path('', views.liste, name='liste'),
    path('<slug:code>/', views.salon, name='salon'),
]
