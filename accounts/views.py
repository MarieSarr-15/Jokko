"""Vues comptes et page d'accueil."""
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.middleware.csrf import get_token
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from games.models import Jeu
from payments.services import PaiementService
from subscriptions.models import Abonnement

from . import presence
from .forms import ConnexionForm, InscriptionForm, MotDePasseForm
from .services import rattacher_invite


def home(request):
    """Page d'accueil Jokkoo."""
    return render(request, 'home.html')


@csrf_exempt
@require_POST
def signaler_presence(request):
    """Une page ouverte dit « je suis là ». Aucun nombre n'est renvoyé : seul l'admin les voit."""
    user = request.user
    # Sans cookie, ce n'est pas une vraie page ouverte ; l'admin ne se compte pas
    if settings.SESSION_COOKIE_NAME in request.COOKIES and not user.is_superuser:
        membre = user.pk if user.is_authenticated and not user.is_guest else None
        presence.signaler(membre, request.guest_id, request.POST.get('lieu', ''))
    return HttpResponse(status=204)


def _entrer(request, form, page, bienvenue):
    """Connecte la personne si le formulaire est bon (page entière ou fenêtre)."""
    fenetre = request.headers.get('X-Requested-With') == 'fetch'
    if request.method == 'POST' and form.is_valid():
        user = form.get_user() if hasattr(form, 'get_user') else form.save()
        invite = request.guest_id
        login(request, user, backend='django.contrib.auth.backends.ModelBackend')
        rattacher_invite(invite, user)
        if fenetre:
            return JsonResponse({'pseudo': user.pseudonyme, 'csrf': get_token(request)})
        messages.success(request, bienvenue.format(user.pseudonyme))
        suite = request.GET.get('next', '')
        if not url_has_allowed_host_and_scheme(suite, {request.get_host()}, request.is_secure()):
            suite = 'home'
        return redirect(suite)
    if fenetre and request.method == 'POST':
        erreurs = [e for liste in form.errors.values() for e in liste]
        return JsonResponse({'erreurs': erreurs}, status=400)
    return render(request, page, {'form': form})


def inscription(request):
    if request.user.is_authenticated:
        return redirect('accounts:profil')
    return _entrer(request, InscriptionForm(request.POST or None), 'accounts/inscription.html',
                   'Bienvenue ! Ton pseudo est {}.')


def connexion(request):
    if request.user.is_authenticated:
        return redirect('accounts:profil')
    return _entrer(request, ConnexionForm(request, data=request.POST or None),
                   'accounts/connexion.html', 'Content de te revoir, {} !')


def deconnexion(request):
    logout(request)
    messages.info(request, 'Tu es déconnecté.')
    return redirect('home')


@login_required
def profil(request):
    user = request.user
    if PaiementService.rattraper(user):
        messages.success(request, 'Paiement reçu ! Ton Premium est actif 🎉')
    abo = Abonnement.objects.filter(utilisateur=user, est_actif=True).order_by('-date_fin').first()
    return render(request, 'accounts/profil.html', {
        'abo': abo,
        'jeux': Jeu.objects.filter(est_actif=True).exclude(moteur=''),
    })


@login_required
def changer_mot_de_passe(request):
    if request.method == 'POST':
        form = MotDePasseForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            messages.success(request, 'Mot de passe modifié.')
            return redirect('accounts:profil')
    else:
        form = MotDePasseForm(request.user)
    return render(request, 'accounts/mot_de_passe.html', {'form': form})
