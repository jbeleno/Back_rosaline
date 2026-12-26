# Rosaline: backend de e-commerce con FastAPI

API de la tienda de la pastelería Rosaline: catálogo, pedidos por encargo con día y franja, pago con PayPal o al recibir, y administración con el tablero del día. El frontend es [front_rosaline](https://github.com/jbeleno/front_rosaline). Proyecto académico (Universidad Surcolombiana).

El despliegue en `rosalinebakery.me` ya no existe: para verlo hay que levantarlo en local.

## Puesta en marcha

Todos los comandos parten de la raíz del repositorio.

```bash
git clone https://github.com/jbeleno/Back_rosaline.git
cd Back_rosaline
```

### Opción A: Docker

Requiere Docker con Compose v2.

```bash
docker compose up --build
```

Levanta PostgreSQL 18, aplica las migraciones, carga datos de ejemplo y deja la API en http://localhost:8000, con PayPal simulado. `docker compose down -v` borra la base y las fotos.

### Opción B: sin Docker

Requiere [uv](https://docs.astral.sh/uv/) 0.11 o posterior (instala él mismo Python 3.14) y PostgreSQL 14 o posterior.

```bash
cd backend_tienda
createdb rosaline
cp .env.example .env
```

Pon la URL de la base en `DATABASE_URL` y:

```bash
uv sync
uv run alembic upgrade head
uv run python -m app.seed
uv run uvicorn app.main:app --reload
```

### Comprobar que funciona

```bash
curl http://localhost:8000/health
curl http://localhost:8000/productos
```

La documentación interactiva está en http://localhost:8000/docs.

Los datos de ejemplo crean dos cuentas, solo para local:

| Rol | Correo | Contraseña |
|---|---|---|
| `super_admin` | `admin@example.com` | `AdminLocal123!` |
| `cliente` | `usuario.prueba@ejemplo.com` | `PasswordSeguro123!` |

### Problemas típicos

- **El front muestra errores de CORS**: `CORS_ORIGINS` tiene que nombrar su origen (`http://localhost:3000`).
- **No llega el código del correo**: sin SMTP no se envía. En desarrollo sale en el registro de la API (`docker compose logs api`).
- **Puerto 8000 ocupado**: `PUERTO=8010 docker compose up` o `uvicorn … --port 8010`, y ajusta `VITE_API_URL` en el front.

## Cómo funciona

[docs/arquitectura.md](../docs/arquitectura.md) explica los módulos, la compra, el modelo de datos y las decisiones.

| Rutas | Quién |
|---|---|
| `/tienda`, `/categorias`, `/productos`, `/entregas` | Todo el mundo |
| `/registro`, `/login`, `/usuarios/pin`, `/usuarios/pin/entrar` | Todo el mundo |
| `POST /pedidos`, `/pedidos/{codigo}` y su pago | Con cuenta o sin ella |
| `/perfil`, `/carrito`, `GET /pedidos`, `/usuarios/yo/contraseña` | Quien tenga sesión, y solo lo suyo |
| `/admin/…` | `admin` y `super_admin`; cambiar roles y borrar administradores, solo `super_admin` |

Crear el primer administrador: `uv run python -m app.crear_superadmin correo@dominio.com`.

### Límites

| Qué | Cuántas veces | Por |
|---|---|---|
| Entrar | 5 en 15 minutos (50 entre todas las cuentas) | IP y correo |
| Pedir un código | 5 por hora (20 entre todas) | IP y correo |
| Probar un código | 5 en 15 minutos (30 por hora entre todas), y 50 por código | IP y correo |
| Hacer pedidos | 30 por hora | IP |
| Pagar o cancelar un pedido | 60 en 15 minutos | IP |
| Tener pedidos sin pagar | 3 a la vez | Cuenta, o correo si se compra sin ella |

Detrás de un proxy hay que pasar la IP real en `X-Forwarded-For` y sin conservar la que mande el navegador: `nginx.conf` y `gunicorn.conf.py` ya lo hacen, y `deploy.sh` se detiene si el nginx instalado no.

## Moneda y pagos

`MONEDA` es la única de la tienda. PayPal no cobra en todas (en pesos colombianos no): con una que no admita, la API no ofrece el pago en línea y solo se puede pagar al recibir. Cambiarla no convierte los precios guardados.

- Con `PAYPAL_CLIENT_ID` y `PAYPAL_CLIENT_SECRET`, la API crea y captura las órdenes. `PAYPAL_API_URL` elige sandbox o producción; con `ENVIRONMENT=production` no arranca apuntando al sandbox.
- Sin credenciales y con `PAYPAL_SIMULADO=true`, la compra se recorre entera sin cobrar. No se admite en producción.

El cliente de PayPal está probado contra un servidor local que habla su protocolo, no contra el sandbox.

## Desarrollo

Antes de publicar, desde la raíz del repositorio:

```bash
./comprobar.sh
```

Pasa estilo, tipos, capas y pruebas con cobertura contra un PostgreSQL 18 propio, y construye la imagen. Necesita uv y Docker, y no toca tus bases. Por separado, desde `backend_tienda`:

```bash
uv run pytest          # con --cov, la cobertura
uv run ruff check .
uv run ruff format .
uv run mypy
uv run lint-imports    # que ningún módulo dependa de uno de más arriba
```

Las pruebas necesitan PostgreSQL. Si `TEST_POSTGRES_URL` apunta a una base **vacía y desechable** usan esa; si no, levantan un servidor propio y temporal con los binarios instalados.

Al cambiar una ruta o un esquema, `uv run python -m app.contrato` actualiza `openapi.json`, de donde el front genera sus tipos.

### Migraciones

```bash
uv run alembic upgrade head
uv run alembic revision --autogenerate -m "describe el cambio"
```

De la versión 1 a la 2 se conservan cuentas, productos, pedidos y carritos abiertos, pero no hay vuelta atrás: haz antes una copia (`pg_dump`). Los pedidos que seguían abiertos salen en el tablero como atrasados, porque no tenían día de entrega, y los de PayPal sin verificar, como pagos por revisar. El frontend de la versión 1 no funciona con esta API; se actualizan juntos.

## Despliegue en Ubuntu

Con el repo clonado en `/var/www/fastapi-ecommerce` y el `.env` de producción en `backend_tienda/` (`ENVIRONMENT=production`):

```bash
cd /var/www/fastapi-ecommerce/backend_tienda
bash deploy.sh
```

Instala nginx y uv, aplica las migraciones con la API parada y deja el servicio en systemd detrás de nginx. Se detiene si falta el `.env`, si no es de producción o si falla una migración. `nginx.conf` trae `server_name api.rosalinebakery.me`: cámbialo por tu dominio y añade HTTPS con certbot. Solo lo instala la primera vez, para no llevarse por delante el certificado: los cambios posteriores se pasan a mano.
