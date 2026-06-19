#!/bin/sh
set -e

echo "==> Aplicando migraciones (esperando a la base de datos si hace falta)..."
until python manage.py migrate --noinput; do
    echo "    Base de datos no disponible aún; reintentando en 3s..."
    sleep 3
done

# Crear superusuario automáticamente si se definieron las variables y aún no existe.
if [ -n "$DJANGO_SUPERUSER_USERNAME" ] && [ -n "$DJANGO_SUPERUSER_PASSWORD" ]; then
    echo "==> Asegurando superusuario '$DJANGO_SUPERUSER_USERNAME'..."
    python manage.py createsuperuser --noinput 2>/dev/null \
        && echo "    Superusuario creado." \
        || echo "    Superusuario ya existía (o se omitió)."
fi

WORKERS="${GUNICORN_WORKERS:-3}"
PORT="${PORT:-8000}"
echo "==> Iniciando Gunicorn con $WORKERS workers en 0.0.0.0:$PORT"
exec gunicorn scanow.wsgi:application \
    --bind "0.0.0.0:$PORT" \
    --workers "$WORKERS" \
    --timeout 120 \
    --access-logfile - \
    --error-logfile -
