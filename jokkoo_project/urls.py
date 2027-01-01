"""URLs principales Jokkoo."""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from accounts.views import home
from amis.views import manifeste, service_worker

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', home, name='home'),
    path('sw.js', service_worker, name='service_worker'),
    path('manifest.webmanifest', manifeste, name='manifeste'),
    path('compte/', include('accounts.urls')),
    path('chat/', include('chat.urls')),
    path('salons/', include('salons.urls')),
    path('amis/', include('amis.urls')),
    path('mystere/', include('mystere.urls')),
    path('matching/', include('matching.urls')),
    path('jeux/', include('games.urls')),
    path('premium/', include('subscriptions.urls')),
    path('paiements/', include('payments.urls')),
    path('moderation/', include('moderation.urls')),
]

admin.site.site_header = 'Jokkoo — Administration'
admin.site.site_title = 'Jokkoo Admin'
admin.site.index_title = 'Tableau de bord'

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATICFILES_DIRS[0])
