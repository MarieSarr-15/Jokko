"""Middleware session : reconnaît le téléphone d'une visite à l'autre."""
import uuid
from datetime import timedelta

from django.urls import reverse
from django.utils import timezone

UN_AN = 365 * 24 * 3600


class GuestSessionMiddleware:
    """Assure un identifiant d'invité anonyme dans la session."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        session = request.session
        request.guest_id = session.get('guest_id') or uuid.uuid4().hex
        # Le signal « en ligne » ne crée jamais de session : arrivé en retard, il effacerait un compte tout neuf
        if 'guest_id' not in session and request.path != reverse('accounts:presence'):
            session['guest_id'] = request.guest_id
        user = request.user
        if user.is_authenticated and not user.is_superuser:
            # Reconnu pendant un an, et l'année repart tant que la personne revient
            vu = session.get('vu', '')
            if vu < (timezone.localdate() - timedelta(days=7)).isoformat():
                session['vu'] = timezone.localdate().isoformat()
                session.set_expiry(UN_AN)
        return self.get_response(request)
