# Jokkoo

Plateforme web — **Rencontre, discute et joue anonymement**.

## Stack

- Django + Django REST Framework + Django Channels (WebSocket)
- Bootstrap + HTML/CSS/JS
- SQLite (dev) / PostgreSQL (prod)

## Démarrage rapide

```bash
python -m venv venv
# Windows
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_jokkoo   # localités, jeux et questions
python manage.py createsuperuser
python manage.py runserver
```

Ouvre http://127.0.0.1:8000/

> Les WebSockets fonctionnent avec `runserver` grâce à Daphne / Channels.

## Apps

| App | Rôle |
|-----|------|
| `accounts` | Inscription, connexion, profil |
| `chat` | Discussions anonymes temps réel |
| `matching` | File d’attente (recherche globale) |
| `games` | Jeux à deux et jeux seuls (questions : `python manage.py charger_jeux`) |
| `subscriptions` | Premium 600 FCFA / 30 jours |
| `payments` | Wave via SasPay (retour + webhook) |
| `moderation` | Signalements & blocages |

## Paiements

Par défaut, paiement à la main : le client écrit son numéro, paie avec le lien Wave Business,
et le compte admin accepte ou refuse sur `/paiements/tableau-de-bord/`.

Paiement automatique (`PAIEMENT_MANUEL=False` dans `.env`) : Wave Sénégal, encaissé par SasPay (https://docs.saspay.me). Premium ne s'active que si SasPay confirme.

Dans `.env` (puis relancer le serveur) :

- `SASPAY_SECRET_KEY` : clé secrète, droit « Payin » seulement
- `SASPAY_WEBHOOK_SECRET` : secret du webhook, événement `transaction.success`, adresse `https://TON-SITE/paiements/webhook/saspay/`

Sans clé, le paiement est fermé. Une clé `sk_test_` est refusée quand `DEBUG=False`.

## Mise en ligne (Render)

Render > New > Blueprint > ce dépôt : `render.yaml` prépare tout. Render demande `ADMIN_EMAIL` et `ADMIN_MOT_DE_PASSE`
(compte admin, créé au premier démarrage). Les données sont sur le disque `/var/data`.
Un seul serveur à la fois : les discussions en direct passent par sa mémoire.
Avec un nom de domaine : `ALLOWED_HOSTS=jokkoo.com,www.jokkoo.com`.
