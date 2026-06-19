#!/bin/sh
# ───────────────────────────────────────────────────────────────────────────
# deploy.sh — Despliegue de ScanOW en un servidor Linux (Ubuntu/Debian).
#
# Hace todo el trabajo del servidor:
#   1. Instala curl y Docker si faltan.
#   2. Detecta la IP pública (o usá la que le pases).
#   3. Genera un .env con SECRET_KEY y contraseñas aleatorias (no lo pisa si ya existe).
#   4. Construye y levanta los contenedores (web + PostgreSQL).
#
# Uso:
#   sh deploy.sh                # detecta la IP pública sola
#   sh deploy.sh 203.0.113.10   # forzar una IP concreta
# ───────────────────────────────────────────────────────────────────────────
set -e

if [ "$(id -u)" -ne 0 ]; then SUDO="sudo"; else SUDO=""; fi

# ─── 0. curl (necesario para detectar IP e instalar Docker) ───────────────────
if ! command -v curl >/dev/null 2>&1; then
    echo "==> Instalando curl..."
    $SUDO apt-get update -qq && $SUDO apt-get install -y -qq curl
fi

# ─── 1. IP pública ────────────────────────────────────────────────────────────
PUBLIC_IP="${1:-}"
if [ -z "$PUBLIC_IP" ]; then
    PUBLIC_IP="$(curl -fsSL https://api.ipify.org 2>/dev/null || true)"
fi
if [ -z "$PUBLIC_IP" ]; then
    echo "ERROR: no se pudo detectar la IP pública. Pasala como argumento: sh deploy.sh TU_IP" >&2
    exit 1
fi
echo "==> IP pública: $PUBLIC_IP"

# ─── 2. Docker ────────────────────────────────────────────────────────────────
if ! command -v docker >/dev/null 2>&1; then
    echo "==> Instalando Docker..."
    curl -fsSL https://get.docker.com | $SUDO sh
else
    echo "==> Docker ya está instalado."
fi

# ─── 3. Generador de secretos ─────────────────────────────────────────────────
gen_secret() {
    if command -v python3 >/dev/null 2>&1; then
        python3 -c "import secrets; print(secrets.token_urlsafe($1))"
    else
        openssl rand -hex "$1"
    fi
}

# ─── 4. Archivo .env (no se sobrescribe si ya existe) ─────────────────────────
if [ ! -f .env ]; then
    echo "==> Generando .env con secretos aleatorios..."
    SECRET_KEY="$(gen_secret 50)"
    DB_PASS="$(gen_secret 24)"
    ADMIN_PASS="$(gen_secret 12)"
    cat > .env <<EOF
SECRET_KEY=$SECRET_KEY
DEBUG=False
ALLOWED_HOSTS=127.0.0.1,localhost,$PUBLIC_IP
CSRF_TRUSTED_ORIGINS=http://$PUBLIC_IP:8000
SESSION_COOKIE_SECURE=False
CSRF_COOKIE_SECURE=False

POSTGRES_DB=scanow
POSTGRES_USER=scanow
POSTGRES_PASSWORD=$DB_PASS
DATABASE_URL=postgres://scanow:$DB_PASS@db:5432/scanow

DJANGO_SUPERUSER_USERNAME=admin
DJANGO_SUPERUSER_EMAIL=admin@example.com
DJANGO_SUPERUSER_PASSWORD=$ADMIN_PASS

GUNICORN_WORKERS=3
TIME_ZONE=America/Bogota
EOF
    echo "==================================================================="
    echo "  Usuario admin:     admin"
    echo "  Contraseña admin:  $ADMIN_PASS"
    echo "  >>> GUARDÁ esta contraseña: no se vuelve a mostrar. <<<"
    echo "==================================================================="
else
    echo "==> .env ya existe; no se toca."
fi

# ─── 5. Levantar ──────────────────────────────────────────────────────────────
echo "==> Construyendo y levantando contenedores (puede tardar la 1ª vez)..."
$SUDO docker compose up -d --build

echo ""
echo "==> ¡Listo! Accedé en:  http://$PUBLIC_IP:8000"
echo "    Recordá abrir el puerto 8000 en el firewall del proveedor Y del SO."
echo "    Ver logs:   $SUDO docker compose logs -f web"
