FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    DJANGO_SETTINGS_MODULE=scanow.settings

# Herramientas de red para el escáner (ping, arp, ip neigh) + setcap para ping.
RUN apt-get update && apt-get install -y --no-install-recommends \
        iputils-ping \
        iproute2 \
        net-tools \
        libcap2-bin \
    && setcap cap_net_raw+ep "$(command -v ping)" \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Instalar dependencias primero (mejor caché de capas).
COPY requirements.txt .
RUN pip install -r requirements.txt

# Copiar el proyecto.
COPY . .

# Generar archivos estáticos en build (SECRET_KEY temporal, no se usa en runtime).
RUN SECRET_KEY=build-only DEBUG=False python manage.py collectstatic --noinput

# Usuario no-root.
RUN useradd --create-home --uid 1000 appuser \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

ENTRYPOINT ["sh", "/app/entrypoint.sh"]
