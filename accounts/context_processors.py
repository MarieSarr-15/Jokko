"""Context processors Jokkoo."""
import re

from django.conf import settings

from amis.views import cle_appli
from moderation.services import reponse_attend


def jokkoo_user(request):
    """Infos utiles dans tous les templates."""
    user = request.user
    est_premium = premium_fini = False
    if user.is_authenticated:
        est_premium = user.est_premium
        premium_fini = not est_premium and user.premium_fini_depuis_peu
    # Seulement sur iPhone : l'icône de l'écran d'accueil doit retrouver ce compte
    agent = request.headers.get('User-Agent', '')
    cle = cle_appli(user) if getattr(user, 'sans_mail', False) and re.search('iPhone|iPad|Macintosh', agent) else ''
    return {
        'cle_appli': cle,
        'guest_id': getattr(request, 'guest_id', ''),
        'est_premium': est_premium,
        'reponse_suggestion': reponse_attend(user, getattr(request, 'guest_id', '-')),
        'parties_gratuites': settings.PARTIES_GRATUITES_JOUR,
        'mysteres_jour': settings.MYSTERES_JOUR,
        'amis_gratuits': settings.AMIS_GRATUITS,
        'salon_messages_jour': settings.SALON_MESSAGES_JOUR,
        'offre_jour': settings.PREMIUM_OFFRES['jour'],
        'offres': settings.PREMIUM_OFFRES.values(),
        'premium_fini': premium_fini,
    }
