"""Pages « Mes discussions » et actions sur les amis."""
import json
import re

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core import signing
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.templatetags.static import static
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from accounts.membres import Refus, membre
from accounts.models import Utilisateur
from accounts.services import compte_du_telephone
from chat.models import Discussion

from . import notifs, services, webpush


@never_cache
def liste(request):
    user, guest_id = request.user, request.guest_id
    contexte = {
        'demandes': services.demandes_recues(user, guest_id),
        'amis': services.mes_amis(user),
        'derniers': services.derniers_inconnus(user, guest_id),
    }
    if membre(user):
        services.reponse_vue(user)
    if contexte['amis'] or any(d['etat'] == 'envoyee' for d in contexte['derniers']):
        contexte['cle_notifs'] = webpush.cle_publique()
    contexte['version'] = services.etat(user, guest_id)['version']
    return render(request, 'amis/liste.html', contexte)


@never_cache
def etat(request):
    return JsonResponse(services.etat(request.user, request.guest_id))


def _discussion(request, pk):
    discussion = get_object_or_404(Discussion, pk=pk)
    if not discussion.est_participant(user=membre(request.user), guest_id=request.guest_id):
        raise Http404
    return discussion


@require_POST
def agir(request, pk, action):
    """demander, accepter ou refuser. Depuis la discussion, la réponse est en JSON."""
    discussion = _discussion(request, pk)
    fenetre = request.headers.get('X-Requested-With') == 'fetch'
    try:
        if action == 'refuser':
            services.refuser(discussion, request.user, request.guest_id)
            etat = 'rien'
        elif action in ('demander', 'accepter'):
            # Sans compte, le téléphone reçoit son pseudo, et la discussion le suit
            user = compte_du_telephone(request)
            discussion.refresh_from_db()
            if action == 'accepter':
                services.accepter(discussion, user)
                etat = 'amis'
            else:
                etat = services.demander(discussion, user)
        else:
            raise Http404
    except Refus as refus:
        if fenetre:
            return JsonResponse({'erreur': refus.message, 'premium': refus.premium}, status=409)
        messages.warning(request, refus.message)
        return redirect('subscriptions:premium' if refus.premium else 'amis:liste')
    if fenetre:
        return JsonResponse({'etat': etat, 'adresse': reverse('chat:salle', args=[pk]) if etat == 'amis' else ''})
    if etat == 'amis':
        return redirect('chat:salle', discussion_id=pk)
    if etat == 'envoyee':
        messages.success(request, 'Demande envoyée. Si la personne accepte, tu la verras ici.')
    return redirect('amis:liste')


@login_required
@require_POST
def retirer(request, pk):
    discussion = _discussion(request, pk)
    if discussion.type_match != 'ami':
        raise Http404
    bloquer = request.POST.get('bloquer') == '1'
    services.retirer(discussion, request.user, bloquer=bloquer)
    messages.success(request, 'C’est bloqué. Vous ne vous retrouverez plus.' if bloquer else 'Cet ami est retiré.')
    return redirect('amis:liste')


# --- Notifications et icône sur l'écran d'accueil ---

@login_required
@require_POST
def appareil(request):
    """Ce téléphone accepte les notifications."""
    try:
        donnees = json.loads(request.body)
        endpoint, cles = donnees['endpoint'], donnees['keys']
        bon = notifs.enregistrer(request.user, endpoint, cles['p256dh'], cles['auth'])
    except (ValueError, KeyError, TypeError):
        bon = False
    if not bon:
        return HttpResponse(status=400)
    request.session['appareil'] = endpoint   # oublié à la déconnexion
    return HttpResponse(status=204)


def service_worker(request):
    r = render(request, 'amis/sw.js', {'icone': static('img/icone-192.png')}, content_type='text/javascript')
    r['Cache-Control'] = 'no-cache'
    return r


SEL = 'jokkoo.appli'


def cle_appli(user):
    """Sur iPhone, l'icône de l'écran d'accueil ne connaît pas le compte de Safari : cette clé le transmet."""
    return signing.dumps(user.pk, salt=SEL)


@never_cache
def manifeste(request):
    cle = request.GET.get('cle', '')
    return JsonResponse({
        'name': 'Jokkoo', 'short_name': 'Jokkoo', 'lang': 'fr', 'id': '/', 'scope': '/',
        'start_url': reverse('amis:entrer', args=[cle]) if re.fullmatch(r'[\w:-]{1,200}', cle) else '/',
        'display': 'standalone', 'background_color': '#0B1B3A', 'theme_color': '#0B1B3A',
        'icons': [{'src': static(f'img/icone-{t}.png'), 'sizes': f'{t}x{t}', 'type': 'image/png'} for t in (192, 512)],
    }, content_type='application/manifest+json')


@never_cache
def entrer(request, cle):
    """Première ouverture de l'icône sur iPhone : retrouve le compte sans mail de Safari, pendant un jour."""
    if not membre(request.user):
        try:
            pk = signing.loads(cle, salt=SEL, max_age=24 * 3600)
        except signing.BadSignature:
            return redirect('home')
        user = Utilisateur.objects.filter(pk=pk, sans_mail=True, is_active=True, is_superuser=False).first()
        if user:
            login(request, user, backend='django.contrib.auth.backends.ModelBackend')
    return redirect('amis:liste')
