"""Notifications sur le téléphone. Le contenu d'un message n'y est jamais montré."""
import logging
from concurrent.futures import ThreadPoolExecutor

from django.db import close_old_connections, transaction
from django.urls import reverse

from chat import presence

from . import webpush
from .models import Appareil

log = logging.getLogger(__name__)
MAX_APPAREILS = 5
# À part : un serveur de notifications lent ne ralentit jamais le site
_facteurs = ThreadPoolExecutor(max_workers=2, thread_name_prefix='notif')


def enregistrer(user, endpoint, p256dh, auth):
    """Retourne False si l'adresse n'est pas celle d'un vrai navigateur."""
    if not (all(isinstance(x, str) for x in (endpoint, p256dh, auth)) and len(endpoint) <= 1000
            and webpush.adresse_acceptee(endpoint) and webpush.cles_acceptees(p256dh, auth)):
        return False
    # Un téléphone n'appartient qu'à un compte : le dernier connecté
    Appareil.objects.update_or_create(
        endpoint=endpoint, defaults={'utilisateur': user, 'p256dh': p256dh, 'auth': auth})
    anciens = Appareil.objects.filter(utilisateur=user).order_by('-id').values_list('pk', flat=True)[MAX_APPAREILS:]
    Appareil.objects.filter(pk__in=list(anciens)).delete()
    return True


def _livrer(appareils, donnees):
    try:
        for pk, endpoint, p256dh, auth in appareils:
            try:
                code = webpush.envoyer(endpoint, p256dh, auth, donnees)
            except OSError as e:
                log.warning('Notification non partie : %s', e)
                continue
            if code in (404, 410):
                Appareil.objects.filter(pk=pk).delete()
            elif code >= 400:
                log.warning('Notification refusée : %s', code)
    except Exception:
        log.exception('Notification')
    finally:
        close_old_connections()


def prevenir(user_id, texte, adresse, sujet):
    """`sujet` : une nouvelle notification du même sujet remplace l'ancienne."""
    def partir():
        appareils = list(Appareil.objects.filter(utilisateur=user_id).values_list('pk', 'endpoint', 'p256dh', 'auth'))
        if appareils:
            _facteurs.submit(_livrer, appareils, {'texte': texte, 'adresse': adresse, 'sujet': sujet})

    transaction.on_commit(partir)


def nouveau_message(discussion, auteur):
    autre = discussion.get_autre(user=auteur)[0]
    if autre and not presence.regardee(discussion.pk, autre.pk):
        prevenir(autre.pk, f'{auteur.get_display_name()} t’a écrit',
                 reverse('chat:salle', args=[discussion.pk]), f'd{discussion.pk}')


def demande(discussion, demandeur):
    autre = discussion.get_autre(user=demandeur)[0]
    if autre:
        prevenir(autre.pk, f'{demandeur.get_display_name()} veut t’ajouter en ami', reverse('amis:liste'), f'd{discussion.pk}')


def acceptee(discussion, demandeur, ami):
    prevenir(demandeur.pk, f'{ami.get_display_name()} a accepté ta demande d’ami',
             reverse('chat:salle', args=[discussion.pk]), f'd{discussion.pk}')
