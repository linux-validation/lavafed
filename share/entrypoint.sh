#!/bin/sh

[ -n "$1" ] && exec "$@"

python3 manage.py migrate --noinput
exec gunicorn3 --bind 0.0.0.0:80 fedweb.wsgi
