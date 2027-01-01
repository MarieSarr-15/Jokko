"""Configuration Django — Jokkoo."""
import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
# En ligne, les données sont sur un disque à part, gardé à chaque mise à jour
DATA_DIR = Path(os.getenv('DATA_DIR') or BASE_DIR)

# Render définit RENDER : jamais de mode développement en ligne par oubli
DEBUG = os.getenv('DEBUG', 'False' if os.getenv('RENDER') else 'True').lower() in ('1', 'true', 'yes')
SECRET_KEY = os.getenv('SECRET_KEY') or ('django-insecure-jokkoo-dev-change-me-in-prod' if DEBUG else '')
if not SECRET_KEY:
    raise ImproperlyConfigured('SECRET_KEY est obligatoire en ligne.')
ALLOWED_HOSTS = [h.strip() for h in os.getenv('ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',') if h.strip()]
if os.getenv('RENDER_EXTERNAL_HOSTNAME'):
    ALLOWED_HOSTS.append(os.environ['RENDER_EXTERNAL_HOSTNAME'])

if not DEBUG:
    # L'hébergeur reçoit le https et transmet en http avec cet en-tête
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    CSRF_TRUSTED_ORIGINS = [f'https://{h}' for h in ALLOWED_HOSTS]
    SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 60 * 60 * 24 * 30

INSTALLED_APPS = [
    'daphne',
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'channels',
    'accounts',
    'chat',
    'matching',
    'games',
    'subscriptions',
    'payments',
    'moderation',
    'salons',
    'mystere',
    'amis',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'accounts.middleware.GuestSessionMiddleware',
]

if not DEBUG:
    # Sert les images, styles et scripts en ligne
    MIDDLEWARE.insert(1, 'whitenoise.middleware.WhiteNoiseMiddleware')
    STORAGES = {
        'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
        'staticfiles': {'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage'},
    }

ROOT_URLCONF = 'jokkoo_project.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'accounts.context_processors.jokkoo_user',
            ],
        },
    },
]

WSGI_APPLICATION = 'jokkoo_project.wsgi.application'
ASGI_APPLICATION = 'jokkoo_project.asgi.application'

# Channels — InMemory en dev (pas besoin de Redis)
CHANNEL_LAYERS = {
    'default': {
        'BACKEND': 'channels.layers.InMemoryChannelLayer',
    }
}

# SQLite en dev ; PostgreSQL si DATABASE_URL est défini
if os.getenv('DATABASE_URL') or os.getenv('POSTGRES_DB'):
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': os.getenv('POSTGRES_DB', 'jokkoo'),
            'USER': os.getenv('POSTGRES_USER', 'jokkoo'),
            'PASSWORD': os.getenv('POSTGRES_PASSWORD', ''),
            'HOST': os.getenv('POSTGRES_HOST', 'localhost'),
            'PORT': os.getenv('POSTGRES_PORT', '5432'),
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': DATA_DIR / 'db.sqlite3',
            # WAL : on peut lire pendant qu'une autre personne écrit
            'OPTIONS': {
                'timeout': 20,
                'transaction_mode': 'IMMEDIATE',
                'init_command': 'PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL;',
            },
        }
    }

AUTH_USER_MODEL = 'accounts.Utilisateur'

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'fr-fr'
TIME_ZONE = 'Africa/Dakar'
USE_I18N = True
USE_TZ = True

STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'

MEDIA_URL = '/media/'
MEDIA_ROOT = DATA_DIR / 'media'
AUDIO_ROOT = DATA_DIR / 'audio_prive'  # jamais servi directement

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

LOGIN_URL = 'accounts:connexion'
LOGIN_REDIRECT_URL = 'home'
LOGOUT_REDIRECT_URL = 'home'

# Premium
PREMIUM_OFFRES = {
    'jour': {'prix': 100, 'jours': 1, 'nom': '1 jour'},
    'semaine': {'prix': 300, 'jours': 7, 'nom': '1 semaine'},
    'mois': {'prix': 600, 'jours': 30, 'nom': '1 mois'},
}
PARTIES_GRATUITES_JOUR = 5   # sans Premium, tous les jeux ensemble
MYSTERES_JOUR = 2            # sans Premium : messages mystère
SALON_MESSAGES_JOUR = 10     # sans Premium : messages écrits dans tous les salons
AMIS_GRATUITS = 3            # sans Premium : nombre d'amis (messages entre amis sans limite)

# Notifications : la clé est créée au premier démarrage et reste avec les données
CLE_NOTIFICATIONS = DATA_DIR / 'cle_notifications.pem'
ADRESSE_SITE = f"https://{os.getenv('RENDER_EXTERNAL_HOSTNAME') or 'jokkoo.onrender.com'}"

# Paiement à la main : lien Wave Business, validé sur /paiements/tableau-de-bord/
# PAIEMENT_MANUEL=False dans .env pour repasser au paiement automatique (SasPay)
PAIEMENT_MANUEL = os.getenv('PAIEMENT_MANUEL', 'True').lower() in ('1', 'true', 'yes')
WAVE_LIEN = 'https://pay.wave.com/m/M_sn_m1CmsZmNr5M9/c/sn/'

# Paiement Wave via SasPay (clés dans .env)
SASPAY_SECRET_KEY = os.getenv('SASPAY_SECRET_KEY', '').strip()
SASPAY_WEBHOOK_SECRET = os.getenv('SASPAY_WEBHOOK_SECRET', '').strip()

REST_FRAMEWORK = {
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticatedOrReadOnly',
    ],
}
