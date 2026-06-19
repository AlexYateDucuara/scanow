"""
Django settings for scanow project.

Configurado para entornos con variables de entorno (12-factor),
listo para empaquetar con Docker y desplegar en red pública.
"""

import os
from pathlib import Path

import dj_database_url

# Carga un archivo .env si existe (útil en desarrollo local sin Docker).
try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass


# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent


def env_bool(name: str, default: bool = False) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in ('1', 'true', 'yes', 'on')


def env_list(name: str, default: str = '') -> list[str]:
    raw = os.environ.get(name, default)
    return [item.strip() for item in raw.split(',') if item.strip()]


# ─── Seguridad ────────────────────────────────────────────────────────────────

# SECURITY WARNING: definí SECRET_KEY por variable de entorno en producción.
SECRET_KEY = os.environ.get(
    'SECRET_KEY',
    'django-insecure-(9&mkpoe(qlg+@d(op@f@lid3@g27q_*n_n1hgx&4#tm1&8s=)',
)

# SECURITY WARNING: nunca dejes DEBUG=True en producción.
DEBUG = env_bool('DEBUG', default=False)

# Hosts/dominios permitidos (separados por coma). En DEBUG se permite todo.
ALLOWED_HOSTS = env_list('ALLOWED_HOSTS', 'localhost,127.0.0.1')
if DEBUG and not ALLOWED_HOSTS:
    ALLOWED_HOSTS = ['*']

# Orígenes confiables para CSRF (necesario tras un proxy HTTPS / dominio público).
# Ej: CSRF_TRUSTED_ORIGINS=https://midominio.com,https://www.midominio.com
CSRF_TRUSTED_ORIGINS = env_list('CSRF_TRUSTED_ORIGINS')

# Render: detecta solo el hostname público del servicio (no hace falta saberlo de antemano).
RENDER_EXTERNAL_HOSTNAME = os.environ.get('RENDER_EXTERNAL_HOSTNAME')
if RENDER_EXTERNAL_HOSTNAME:
    ALLOWED_HOSTS.append(RENDER_EXTERNAL_HOSTNAME)
    CSRF_TRUSTED_ORIGINS.append(f'https://{RENDER_EXTERNAL_HOSTNAME}')


# ─── Aplicaciones ───────────────────────────────────────────────────────────────

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'scanner',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    # WhiteNoise sirve los archivos estáticos en producción (sin nginx aparte).
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'scanow.urls'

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
            ],
        },
    },
]

WSGI_APPLICATION = 'scanow.wsgi.application'


# ─── Base de datos ──────────────────────────────────────────────────────────────
# Usa DATABASE_URL (PostgreSQL en Docker). Si no está definida, cae a SQLite
# para desarrollo local rápido.
# Ej: DATABASE_URL=postgres://scanow:password@db:5432/scanow

DATABASES = {
    'default': dj_database_url.config(
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
        conn_max_age=600,
        conn_health_checks=True,
    )
}


# ─── Validación de contraseñas ──────────────────────────────────────────────────

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]


# ─── Internacionalización ─────────────────────────────────────────────────────────

LANGUAGE_CODE = 'es'

LOGIN_URL = '/login/'
LOGIN_REDIRECT_URL = '/'
LOGOUT_REDIRECT_URL = '/login/'

TIME_ZONE = os.environ.get('TIME_ZONE', 'UTC')

USE_I18N = True

USE_TZ = True


# ─── Archivos estáticos ───────────────────────────────────────────────────────────

STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

STORAGES = {
    'default': {
        'BACKEND': 'django.core.files.storage.FileSystemStorage',
    },
    'staticfiles': {
        'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage',
    },
}


# ─── Tipo de clave primaria por defecto ───────────────────────────────────────────

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'


# ─── Endurecimiento para producción (solo cuando DEBUG=False) ──────────────────────

if not DEBUG:
    # Respeta el header del proxy inverso que termina TLS (nginx/Traefik/Caddy).
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    X_FRAME_OPTIONS = 'DENY'

    # Cookies solo-HTTPS. IMPORTANTE: si accedés por HTTP plano (por IP, sin TLS),
    # poné COOKIE_SECURE=False o el login no funcionará (la cookie no se enviará).
    SESSION_COOKIE_SECURE = env_bool('SESSION_COOKIE_SECURE', default=True)
    CSRF_COOKIE_SECURE = env_bool('CSRF_COOKIE_SECURE', default=True)

    # Activá esto solo cuando ya tengas HTTPS configurado, o quedarás bloqueado.
    SECURE_SSL_REDIRECT = env_bool('SECURE_SSL_REDIRECT', default=False)
    SECURE_HSTS_SECONDS = int(os.environ.get('SECURE_HSTS_SECONDS', '0'))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool('SECURE_HSTS_INCLUDE_SUBDOMAINS', default=True)
    SECURE_HSTS_PRELOAD = env_bool('SECURE_HSTS_PRELOAD', default=True)
