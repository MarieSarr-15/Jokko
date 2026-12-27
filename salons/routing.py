from django.urls import re_path

from . import consumers

websocket_urlpatterns = [
    re_path(r'ws/salon/(?P<code>[a-z]+)/$', consumers.SalonConsumer.as_asgi()),
]
