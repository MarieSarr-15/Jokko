"""Envoi d'une notification à un navigateur (normes RFC 8291 et 8292)."""
import base64
import json
import os
import threading
import time
import urllib.error
import urllib.request
from functools import lru_cache
from urllib.parse import urlsplit

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from django.conf import settings

# Les seuls serveurs à qui on écrit : ceux de Google, Mozilla, Apple et Microsoft
SERVEURS = ('fcm.googleapis.com', '.push.services.mozilla.com', '.push.apple.com', '.notify.windows.com')
_verrou = threading.Lock()


def b64(octets):
    return base64.urlsafe_b64encode(octets).rstrip(b'=').decode()


def de_b64(texte):
    return base64.urlsafe_b64decode(texte + '=' * (-len(texte) % 4))


def adresse_acceptee(endpoint):
    try:
        u = urlsplit(endpoint)
        hote, port = u.hostname or '', u.port
    except ValueError:
        return False
    return u.scheme == 'https' and port in (None, 443) and not u.username and any(
        hote.endswith(s) if s.startswith('.') else hote == s for s in SERVEURS)


def cles_acceptees(p256dh, auth):
    try:
        ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), de_b64(p256dh))
        return len(de_b64(auth)) == 16
    except ValueError:
        return False


def _point(cle):
    return cle.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)


@lru_cache(maxsize=1)
def cle_du_site():
    """Créée une seule fois et gardée avec les données : la changer couperait toutes les notifications."""
    fichier = settings.CLE_NOTIFICATIONS
    with _verrou:
        if not fichier.exists():
            pem = ec.generate_private_key(ec.SECP256R1()).private_bytes(
                serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
            provisoire = fichier.with_suffix('.tmp')
            provisoire.write_bytes(pem)
            os.replace(provisoire, fichier)
        return serialization.load_pem_private_key(fichier.read_bytes(), None)


def cle_publique():
    return b64(_point(cle_du_site().public_key()))


def chiffrer(contenu, p256dh, auth, sel=None, ephemere=None):
    """Seul le téléphone de la personne peut lire le contenu."""
    sel, ephemere = sel or os.urandom(16), ephemere or ec.generate_private_key(ec.SECP256R1())
    elle, nous = de_b64(p256dh), _point(ephemere.public_key())
    secret = ephemere.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), elle))

    def deriver(sel_, cle, info, longueur):
        return HKDF(hashes.SHA256(), longueur, sel_, info).derive(cle)

    ikm = deriver(de_b64(auth), secret, b'WebPush: info\0' + elle + nous, 32)
    cle = deriver(sel, ikm, b'Content-Encoding: aes128gcm\0', 16)
    nonce = deriver(sel, ikm, b'Content-Encoding: nonce\0', 12)
    entete = sel + (4096).to_bytes(4, 'big') + bytes([len(nous)]) + nous
    return entete + AESGCM(cle).encrypt(nonce, contenu + b'\x02', None)


def _jeton(endpoint):
    u = urlsplit(endpoint)
    corps = '.'.join(b64(json.dumps(x).encode()) for x in (
        {'typ': 'JWT', 'alg': 'ES256'},
        {'aud': f'{u.scheme}://{u.netloc}', 'exp': int(time.time()) + 12 * 3600, 'sub': settings.ADRESSE_SITE}))
    r, s = decode_dss_signature(cle_du_site().sign(corps.encode(), ec.ECDSA(hashes.SHA256())))
    return f'{corps}.{b64(r.to_bytes(32, "big") + s.to_bytes(32, "big"))}'


def envoyer(endpoint, p256dh, auth, donnees):
    """Code de réponse du serveur de notifications (404 ou 410 : ce téléphone n'en veut plus)."""
    requete = urllib.request.Request(
        endpoint, method='POST', data=chiffrer(json.dumps(donnees).encode(), p256dh, auth),
        headers={'Authorization': f'vapid t={_jeton(endpoint)}, k={cle_publique()}',
                 'Content-Encoding': 'aes128gcm', 'Content-Type': 'application/octet-stream',
                 'TTL': '86400', 'Urgency': 'high'})
    try:
        with urllib.request.urlopen(requete, timeout=10) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
