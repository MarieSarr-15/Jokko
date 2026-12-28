"""Context processors Jokkoo."""
from django.conf import settings

from moderation.services import reponse_attend


def jokkoo_user(request):
    """Infos utiles dans tous les templates."""
    user = request.user
    est_premium = False
    if user.is_authenticated:
        est_premium = user.est_premium
    return {
        'guest_id': getattr(request, 'guest_id', ''),
        'est_premium': est_premium,
        'reponse_suggestion': reponse_attend(user, getattr(request, 'guest_id', '-')),
        'parties_gratuites': settings.PARTIES_GRATUITES_JOUR,
        'mysteres_jour': settings.MYSTERES_JOUR,
        'salon_messages_jour': settings.SALON_MESSAGES_JOUR,
        'premium_prix': settings.PREMIUM_PRIX_FCFA,
    }
