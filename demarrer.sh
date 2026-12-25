#!/usr/bin/env bash
# Démarrage en ligne (Render)
set -e
python manage.py migrate --noinput
python manage.py charger_jeux
python manage.py creer_admin
python manage.py clearsessions
exec daphne -b 0.0.0.0 -p "${PORT:-10000}" jokkoo_project.asgi:application
