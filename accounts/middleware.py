"""Middleware session invité anonyme."""
import uuid


class GuestSessionMiddleware:
    """Assure un identifiant d'invité anonyme dans la session."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if 'guest_id' not in request.session:
            request.session['guest_id'] = uuid.uuid4().hex
        request.guest_id = request.session['guest_id']
        return self.get_response(request)
