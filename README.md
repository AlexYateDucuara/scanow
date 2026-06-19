# ScanOW

Escáner de red en Django: escanea rangos de IPs y muestra qué equipos están
online/offline, su hostname y tiempo de respuesta. Detección por **ARP + ICMP/TCP**.

## Cómo funciona la detección (importante)

El escaneo se basa en la **tabla ARP** del sistema (capa de enlace) más ping ICMP/TCP.
Esto implica:

- **Solo descubre equipos de la misma red local (LAN)** a la que está conectada la
  máquina que ejecuta la app. ARP no cruza routers ni internet.
- En **Docker con red bridge** (lo normal), el contenedor solo ve su red virtual, no
  tu LAN. Para escanear tu LAN real desde Docker necesitás `network_mode: host` +
  capacidades `NET_RAW`/`NET_ADMIN` (**solo Linux**; ver `docker-compose.yml`).
- En un **servidor público (cloud/VPS)** el escaneo solo verá la red de ese servidor,
  **nunca tu LAN doméstica/empresarial**.

> ⚠️ Escaneá únicamente redes que tengas autorización para auditar.

## Requisitos

- Docker y Docker Compose.

## Despliegue gratis en Render (sin servidor)

El repo incluye [`render.yaml`](render.yaml) (Blueprint): Render crea el servicio web
(desde el Dockerfile) **y** una base PostgreSQL gratis, ya conectados.

1. Subí el repo a GitHub.
2. En [dashboard.render.com](https://dashboard.render.com) → **New → Blueprint** → conectá este repo.
3. Render detecta `render.yaml`. Te pedirá la contraseña del admin (`DJANGO_SUPERUSER_PASSWORD`).
4. **Apply**. Al terminar, tu app queda en `https://scanow.onrender.com` (HTTPS automático).
   - `ALLOWED_HOSTS` y `CSRF_TRUSTED_ORIGINS` se autoconfiguran con el hostname de Render.

Notas del plan gratis: el servicio **se duerme tras 15 min** sin tráfico (el primer
acceso luego tarda ~1 min) y la **base gratis caduca a los ~30 días**. El escaneo solo
verá la red de Render (no tu LAN) — es una vitrina de la app.

## Despliegue rápido en un servidor (Ubuntu/Debian)

En el servidor, tras clonar el repo:

```bash
sh deploy.sh            # instala Docker, genera .env y levanta todo
# o forzando la IP:  sh deploy.sh 203.0.113.10
```

Imprime la contraseña del admin al final (guardala). Luego abrí el puerto 8000
en el firewall del proveedor **y** del SO, y entrá en `http://TU_IP:8000`.

## Puesta en marcha con Docker

```bash
# 1. Configurar variables de entorno
cp .env.example .env
# Editá .env: poné un SECRET_KEY aleatorio y contraseñas seguras.

# 2. Construir y levantar (web + PostgreSQL)
docker compose up -d --build

# 3. La app queda en http://localhost:8000
#    El superusuario se crea solo si definiste DJANGO_SUPERUSER_* en .env.
```

Comandos útiles:

```bash
docker compose logs -f web        # ver logs
docker compose exec web python manage.py createsuperuser   # crear usuario manual
docker compose down               # detener (los datos persisten en el volumen pgdata)
docker compose down -v            # detener y BORRAR la base de datos
```

### Escanear la LAN desde Docker (solo Linux)

Descomentá el bloque `network_mode: host` + `cap_add` en `docker-compose.yml`.
Con `network_mode: host` la app queda directamente en el `:8000` del host y el
mapeo de `ports` se ignora. No publiques esa instancia en internet.

## Publicar la imagen (Docker Hub / GHCR)

```bash
docker build -t TU_USUARIO/scanow:latest .
docker push TU_USUARIO/scanow:latest
```

## Desarrollo local sin Docker

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
# Sin DATABASE_URL usa SQLite automáticamente; DEBUG=True para desarrollo.
DEBUG=True python manage.py migrate
DEBUG=True python manage.py runserver
```

## Variables de entorno

Ver [`.env.example`](.env.example). Las clave:

| Variable | Descripción |
|---|---|
| `SECRET_KEY` | Clave secreta de Django (obligatoria en producción). |
| `DEBUG` | `True`/`False`. En producción siempre `False`. |
| `ALLOWED_HOSTS` | Hosts/dominios permitidos, separados por coma. |
| `CSRF_TRUSTED_ORIGINS` | Orígenes `https://` confiables tras proxy HTTPS. |
| `DATABASE_URL` | Cadena de conexión PostgreSQL. |
| `DJANGO_SUPERUSER_*` | Crea un superusuario al arrancar (opcional). |

## Notas de despliegue público

- Poné `DEBUG=False` y un `SECRET_KEY` fuerte y único.
- Serví detrás de un proxy inverso con **HTTPS** (nginx/Traefik/Caddy) y activá
  `SECURE_SSL_REDIRECT=True` + `SECURE_HSTS_SECONDS` una vez tengas TLS.
- Los archivos estáticos los sirve **WhiteNoise** (no requiere nginx aparte).
