# Rosaline: backend de e-commerce con FastAPI

[![CI](https://github.com/jbeleno/Back_rosaline/actions/workflows/ci.yml/badge.svg)](https://github.com/jbeleno/Back_rosaline/actions/workflows/ci.yml)

API REST de la tienda de la panadería Rosaline: catálogo, clientes, carritos y pedidos, con autenticación JWT por roles y auditoría de cambios. El frontend es [front_rosaline](https://github.com/jbeleno/front_rosaline). Proyecto académico (Universidad Surcolombiana).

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

Levanta PostgreSQL 18, aplica las migraciones, carga datos de ejemplo y deja la API en http://localhost:8000. `docker compose down -v` borra la base.

### Opción B: sin Docker

Requiere [uv](https://docs.astral.sh/uv/) 0.11 o posterior (instala él mismo Python 3.14).

```bash
cd backend_tienda
cp .env.example .env
uv sync
```

Edita `.env` y elige la base de datos:

- **PostgreSQL** (14 o posterior): crea una base vacía con `createdb rosaline`, pon su URL en `DATABASE_URL` y ejecuta `uv run alembic upgrade head`.
- **SQLite**, para probar sin instalar nada: `DATABASE_URL=sqlite:///./rosaline.db`. No hay migraciones ni auditoría (los triggers son de PostgreSQL). Si la creaste con una versión anterior, bórrala.

Después:

```bash
uv run python -m app.seed
uv run uvicorn app.main:app --reload
```

### Comprobar que funciona

```bash
curl http://localhost:8000/health
curl http://localhost:8000/productos/
```

La documentación interactiva está en http://localhost:8000/docs.

Los datos de ejemplo crean dos cuentas, solo para local:

| Rol | Correo | Contraseña |
|---|---|---|
| `super_admin` | `admin@example.com` | `AdminLocal123!` |
| `cliente` | `usuario.prueba@ejemplo.com` | `PasswordSeguro123!` |

### Problemas típicos

- **El front muestra errores de CORS**: `CORS_ORIGINS` tiene que nombrar su origen (`http://localhost:3000`); con `*` el navegador bloquea las peticiones con credenciales.
- **Registré una cuenta y no llega el PIN**: sin SMTP no se envía correo. Léelo en la base: `SELECT token_confirmacion FROM usuarios WHERE correo = '...';` (con Docker: `docker compose exec db psql -U rosaline -c "..."`).
- **La base ya existía sin migraciones** (creada al arrancar en desarrollo): parte de una base vacía y ejecuta `uv run alembic upgrade head`. `stamp head` no añadiría las columnas ni los triggers.
- **Puerto 8000 ocupado**: `uv run uvicorn app.main:app --port 8010` y ajusta `VITE_API_URL` en el front.

## Autenticación y roles

`POST /login` con `{"correo", "contraseña"}` devuelve un token que se envía como `Authorization: Bearer <token>`. Las cuentas nuevas se confirman con un PIN de 6 dígitos (15 minutos) en `/usuarios/confirmar-cuenta`.

Hay tres roles: `cliente`, `admin` y `super_admin`. El registro crea siempre un `cliente` y solo un `super_admin` cambia roles. El rol se lee de la base en cada petición, así que retirarlo tiene efecto al momento.

### Primer super_admin

En una base sin datos de ejemplo:

```bash
cd backend_tienda
uv run python -m app.crear_superadmin correo@tudominio.com
```

Pide la contraseña por teclado, o la toma de `SUPERADMIN_PASSWORD`. Si la cuenta ya existe la asciende y le pone esa contraseña. Con Docker: `docker compose exec api /app/.venv/bin/python -m app.crear_superadmin correo@tudominio.com`.

### Qué puede hacer cada rol

Sin sesión: `/`, `/health`, leer categorías y productos, registro, login y los flujos de PIN.

| Rutas | `cliente` | `admin` y `super_admin` |
|---|---|---|
| Crear, editar y borrar categorías y productos | No | Sí |
| `GET /clientes/`, `DELETE /clientes/{id}`, `GET /carritos/`, `DELETE /pedidos/{id}` | No | Sí |
| `/usuarios/`, `/usuarios/{id}` (ver, editar, borrar) | No | Sí; un `admin` solo edita clientes o a sí mismo, y el rol y la verificación los cambia solo `super_admin` |
| `/audit/` | No | Sí |
| `/clientes/`, `/clientes/{id}`, `/clientes/usuario/{id}` | Solo su perfil | Todos |
| `/carritos`, `/detalle_carrito`, `/clientes/{id}/carritos` | Solo los suyos, sin moverlos a otra cuenta | Todos |
| `/pedidos`, `/detalle_pedidos`, `/clientes/{id}/pedidos` | Solo los suyos; los cambia mientras están "pendiente" y sin pago en revisión | Todos |
| `POST /pedidos/{id}/pago` | Solo los suyos | Todos |
| `/usuarios/me`, `/usuarios/cambiar-contraseña-autenticado` | Su cuenta | Su cuenta |

### Intentos

- Login: 5 fallos seguidos bloquean la cuenta 15 minutos (429). Cambiar la contraseña con PIN la desbloquea.
- PIN: cada uno se invalida a los 5 fallos. A los 10 fallos de una cuenta, aunque pida PIN nuevos, se bloquea 1 hora.

No hay límite por IP ni en el envío de correos.

## Precios y pagos

El precio de cada línea y el total salen de la base; `precio_unitario`, `subtotal` y el estado que mande un cliente se ignoran. Un carrito abierto muestra el precio vigente.

Tras aprobar el pago en PayPal, el front llama a `POST /pedidos/{id}/pago` con `paypal_order_id`:

- Con `PAYPAL_CLIENT_ID` y `PAYPAL_CLIENT_SECRET`, el servidor consulta la orden y solo pasa a "Pago confirmado" si está completada y lo cobrado en USD es el total del pedido (200; si no coincide, 400).
- Sin credenciales, o si PayPal no responde, el pedido sigue "pendiente" con el id de la orden guardado (202). Se revisa en PayPal y un administrador cambia el estado.
- Una orden no sirve para dos pedidos.

Con Docker, exporta las dos variables antes de `docker compose up`. La verificación está probada con PayPal simulado, no contra el sandbox real.

## Auditoría

En PostgreSQL, un trigger por tabla guarda en `audit_log` cada alta, cambio y borrado (lo crean las migraciones). `app/audit.py` añade a cada fila el usuario, la IP y el endpoint de la petición. No se guardan contraseñas ni PIN. Se consulta en `/audit/` (solo administradores).

## Migraciones

```bash
uv run alembic upgrade head
uv run alembic revision --autogenerate -m "describe el cambio"
uv run alembic downgrade -1
```

## Endpoints

| Ruta | Contenido |
|---|---|
| `/login`, `/usuarios/` | Autenticación, registro, recuperación y gestión de usuarios |
| `/clientes/` | Perfiles de cliente |
| `/categorias/`, `/productos/` | Catálogo (lectura pública) |
| `/carritos/`, `/detalle_carrito/` | Carrito |
| `/pedidos/`, `/detalle_pedidos/` | Pedidos |
| `/audit/` | Auditoría |

## Tests

```bash
cd backend_tienda
uv run pytest
uv run ruff check .
```

Usan SQLite en memoria y no necesitan `.env` salvo `SECRET_KEY` y `DATABASE_URL` (los fija `tests/conftest.py`). Las pruebas de migraciones y auditoría se saltan salvo que apuntes `TEST_POSTGRES_URL` a una base vacía y desechable.

## Estructura

```
backend_tienda/
├── app/
│   ├── main.py           # rutas y CORS
│   ├── crud.py           # acceso a datos y reglas de negocio
│   ├── models.py         # SQLAlchemy
│   ├── schemas.py        # Pydantic
│   ├── auth.py           # JWT, bcrypt y roles
│   ├── audit.py          # contexto de auditoría
│   ├── email_service.py  # envío de PIN por SMTP
│   ├── database.py
│   └── seed.py           # datos de ejemplo
├── alembic/versions/
├── tests/
├── Dockerfile
└── deploy.sh, gunicorn.conf.py, nginx.conf, fastapi-ecommerce.service
```

## Despliegue en Ubuntu

Con el repo clonado en `/var/www/fastapi-ecommerce` y el `.env` de producción en `backend_tienda/`:

```bash
cd /var/www/fastapi-ecommerce/backend_tienda
bash deploy.sh
```

Instala nginx y uv, sincroniza dependencias con gunicorn (`uv sync --group prod`), aplica migraciones y deja el servicio en systemd detrás de nginx. `nginx.conf` trae `server_name api.rosalinebakery.me`: cámbialo por tu dominio.

## Pendiente

- El registro público acepta cualquier `rol`, incluido `super_admin`. Hay que cerrarlo antes de exponer la API.
- Los precios de los detalles de carrito y pedido los envía el cliente.
- Sin límite de intentos en login ni en los PIN.
- La auditoría de `usuarios` guarda el hash de la contraseña.
