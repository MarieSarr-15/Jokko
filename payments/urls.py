from django.urls import path
from django.views.generic import RedirectView

from . import views

app_name = 'payments'

urlpatterns = [
    path('initier/', views.initier, name='initier'),
    path('declarer/', views.declarer, name='declarer'),
    path('jai-paye/', views.jai_paye, name='jai_paye'),
    path('etat/', views.etat, name='etat'),
    path('tableau-de-bord/', views.tableau, name='tableau'),
    path('a-valider/', RedirectView.as_view(pattern_name='payments:tableau')),
    path('decider/<str:reference>/', views.decider, name='decider'),
    path('retour/<str:reference>/', views.retour, name='retour'),
    path('webhook/saspay/', views.webhook_saspay, name='webhook_saspay'),
]
