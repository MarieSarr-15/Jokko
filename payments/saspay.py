"""Client SasPay : paiement Wave Sénégal (https://docs.saspay.me)."""
import json
import logging
import urllib.error
import urllib.request
import uuid

from django.conf import settings

log = logging.getLogger(__name__)

BASE_LIVE = 'https://api.saspay.me/api/v1'
BASE_TEST = 'https://sandbox-api.saspay.me/api/v1'
RESEAU = 'wave_sn'


class SaspayErreur(Exception):
    """Appel impossible ou refusé. `statut` = code HTTP, ou None si pas de réponse."""

    def __init__(self, message, statut=None):
        super().__init__(message)
        self.statut = statut


class _SansRedirection(urllib.request.HTTPRedirectHandler):
    """Ne jamais suivre une redirection : la clé partirait avec."""

    def redirect_request(self, *args, **kwargs):
        return None


_ouvreur = urllib.request.build_opener(_SansRedirection)


def est_test():
    return settings.SASPAY_SECRET_KEY.startswith('sk_test_')


def disponible():
    """Une clé de test est refusée en ligne : elle donnerait Premium sans argent."""
    if not settings.SASPAY_SECRET_KEY:
        return False
    return settings.DEBUG or not est_test()


def _appeler(methode, chemin, corps=None, cle_unique=None):
    if not disponible():
        raise SaspayErreur('clé absente')
    entetes = {
        'Authorization': f'Bearer {settings.SASPAY_SECRET_KEY}',
        'Accept': 'application/json',
        'User-Agent': 'python-client',
    }
    donnees = None
    if corps is not None:
        donnees = json.dumps(corps).encode()
        entetes['Content-Type'] = 'application/json'
    if cle_unique:
        entetes['Idempotency-Key'] = cle_unique
    requete = urllib.request.Request(
        (BASE_TEST if est_test() else BASE_LIVE) + chemin,
        data=donnees, headers=entetes, method=methode,
    )
    try:
        with _ouvreur.open(requete, timeout=15) as reponse:
            contenu = json.loads(reponse.read())
    except urllib.error.HTTPError as e:
        texte = e.read(1000).decode('utf-8', 'replace')
        raise SaspayErreur(texte, e.code) from e
    except (OSError, ValueError) as e:
        raise SaspayErreur(type(e).__name__) from e
    data = contenu.get('data') if isinstance(contenu, dict) else None
    if not isinstance(data, dict):
        raise SaspayErreur('réponse inattendue')
    return data


def creer_paiement(paiement, telephone, url_retour):
    """Crée le paiement Wave. Retourne (id SasPay, adresse Wave ou '')."""
    corps = {
        'amount': f'{paiement.montant}.00',
        'currency': 'XOF',
        'country': 'SN',
        'network': RESEAU,
        'description': 'Jokkoo Premium 1 mois',
        'customer': {
            'email': paiement.utilisateur.email,
            'first_name': paiement.utilisateur.get_display_name(),
            'last_name': 'Jokkoo',
            'phone': telephone,
        },
        'metadata': {'reference': paiement.reference},
        # Le client paie exactement le prix affiché ; les frais sont pour Jokkoo.
        'fee_charge_mode': 'DEDUCTED',
        'return_url': url_retour,
    }

    def envoyer(cle):
        try:
            return _appeler('POST', '/payments/softpay/', corps, cle)
        except SaspayErreur as e:
            if e.statut is not None or not disponible():
                raise
            # Pas de réponse : même clé unique, donc jamais deux paiements.
            return _appeler('POST', '/payments/softpay/', corps, cle)

    try:
        data = envoyer(paiement.reference)
    except SaspayErreur as e:
        # Une adresse locale (127.0.0.1) peut être refusée : on s'en passe.
        if e.statut not in (400, 422) or 'return_url' not in str(e):
            raise
        del corps['return_url']
        data = envoyer(f'{paiement.reference}-B')

    try:
        identifiant = str(uuid.UUID(str(data.get('id'))))
    except ValueError as e:
        raise SaspayErreur('identifiant absent') from e
    url = str(data.get('checkout_url') or '')
    if url and not url.startswith('https://'):
        raise SaspayErreur('adresse de paiement non sécurisée')
    return identifiant, url


def verifier_paiement(identifiant):
    """État réel du paiement chez SasPay."""
    data = _appeler('GET', f'/payments/{uuid.UUID(identifiant)}/verify/')
    if str(data.get('id')) != identifiant:
        raise SaspayErreur('mauvais paiement reçu')
    return data
