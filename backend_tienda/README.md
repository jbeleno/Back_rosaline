# Rosaline — Backend de e-commerce con FastAPI

[![Python](https://img.shields.io/badge/Python-3.11+-3670A0?style=flat-square&logo=python&logoColor=ffdd54)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0-D71F00?style=flat-square)](https://www.sqlalchemy.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-336791?style=flat-square&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Alembic](https://img.shields.io/badge/Alembic-1.14-blue?style=flat-square)](https://alembic.sqlalchemy.org/)
[![Pytest](https://img.shields.io/badge/Pytest-8.3-0A9EDC?style=flat-square&logo=pytest&logoColor=white)](https://pytest.org/)
[![Gunicorn](https://img.shields.io/badge/Gunicorn-23-499848?style=flat-square&logo=gunicorn&logoColor=white)](https://gunicorn.org/)
[![Nginx](https://img.shields.io/badge/Nginx-009639?style=flat-square&logo=nginx&logoColor=white)](https://nginx.org/)

Backend de tienda online con FastAPI: gestión de productos, categorías, usuarios, clientes, carritos y pedidos. Incluye **autenticación JWT con roles**, **auditoría de cambios**, **migraciones con Alembic**, **suite de tests por dominio** y un **pipeline de despliegue completo** (gunicorn + nginx + systemd) para Ubuntu.

> Pareja con [front_rosaline](https://github.com/jbeleno/front_rosaline). Proyecto académico (USCO) construido con prácticas de producción real, no como toy app.

---

## Highlights

- 🔐 **Auth JWT con roles** (`super_admin`, `admin`, `cliente`) y dependencies tipo `require_admin`, `require_super_admin`, `require_cliente_or_admin`, `verify_resource_owner`.
- 📜 **Auditoría automática** vía SQLAlchemy event listeners (`audit.py`) — cada cambio queda trazado con contexto de usuario.
- 🗄️ **Migraciones con Alembic** — `create_all()` solo se usa en development cuando no hay versiones de Alembic.
- ✉️ **Email service** (`email_service.py`) para confirmaciones y notificaciones.
- 🧪 **Tests por dominio** (`test_auth.py`, `test_usuarios.py`, `test_productos.py`, `test_carritos.py`, `test_pedidos.py`) con pytest + httpx.
- 🚀 **Despliegue completo** en Ubuntu: `deploy.sh` + `nginx.conf` + `gunicorn.conf.py` + `fastapi-ecommerce.service` (systemd).

## Stack

| Categoría | Tecnología |
|---|---|
| Framework | FastAPI 0.115 (async-ready) |
| ORM | SQLAlchemy 2.0 |
| Migraciones | Alembic 1.14 |
| Validación | Pydantic 2.10 + email-validator |
| Auth | python-jose (JWT) + passlib + bcrypt 4.0.1 |
| Base de datos | PostgreSQL (compatible con Aurora, RDS, Neon, Supabase) |
| Servidor (dev) | uvicorn |
| Servidor (prod) | gunicorn + uvicorn workers |
| Reverse proxy | nginx |
| Process manager | systemd |
| Tests | pytest, pytest-asyncio, pytest-cov, httpx |

---

## Quick start

### 1. Variables de entorno

```bash
cp .env.example .env
# Editar .env con DATABASE_URL y SECRET_KEY
```

### 2. Instalar y correr

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Aplicar migraciones (recomendado)
alembic upgrade head

# Levantar servidor
uvicorn app.main:app --reload
```

### 3. Verificar

- API: http://localhost:8000
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

---

## Arquitectura del módulo

```
app/
├── main.py            # FastAPI app + routes + CORS + tags_metadata
├── models.py          # SQLAlchemy ORM (Usuario, Cliente, Producto, Categoria, Pedido, Carrito, ...)
├── schemas.py         # Pydantic schemas (input/output)
├── crud.py            # Capa de acceso a datos
├── auth.py            # JWT, roles, dependencies de seguridad
├── audit.py           # Event listeners para auditoría automática
├── email_service.py   # Notificaciones por email
└── database.py        # Engine, sessionmaker, lectura de DATABASE_URL
```

### Flujo de auditoría

`audit.py` registra event listeners de SQLAlchemy (`before_insert`, `before_update`, `before_delete`) que persisten cambios con metadata de usuario. El contexto se inyecta vía `set_audit_context()` desde middleware/dependencies y se limpia con `clear_audit_context()` después de la request.

### Migraciones

```bash
# Crear nueva migración
alembic revision --autogenerate -m "describe change"

# Aplicar
alembic upgrade head

# Revertir una versión
alembic downgrade -1
```

Migraciones existentes en `alembic/versions/`:

| Revisión | Descripción |
|---|---|
| `8be8ab10d255` | Add cascade to foreign keys |
| `9263c2bef436` | Change token_confirmacion to PIN |
| `a1b2c3d4e5f6` | Fix audit trigger registro_id null |

---

## Endpoints (resumen)

API documentada en `/docs`. Recursos principales:

| Recurso | Descripción |
|---|---|
| `/auth/login`, `/auth/register` | Autenticación con JWT |
| `/usuarios/` | CRUD de usuarios + roles |
| `/clientes/` | Gestión de clientes |
| `/productos/`, `/categorias/` | Catálogo |
| `/carritos/` | Carrito de compras |
| `/pedidos/`, `/detalles/` | Órdenes y line items |
| `/audit/` | Consulta de logs de auditoría |

---

## Tests

```bash
# Todas las pruebas
pytest

# Por dominio
pytest tests/test_auth.py
pytest tests/test_pedidos.py

# Con cobertura
pytest --cov=app --cov-report=html
# Reporte en htmlcov/index.html
```

Estructura:

```
tests/
├── conftest.py        # Fixtures: client, auth tokens, sample data
├── test_auth.py       # Login, registro, JWT, roles
├── test_usuarios.py   # CRUD usuarios + autorización
├── test_productos.py  # Catálogo
├── test_carritos.py   # Lógica de carrito
└── test_pedidos.py    # Flujo de orden
```

---

## Despliegue en producción (Ubuntu 22.04)

El repo incluye un pipeline completo para servidor Ubuntu con **gunicorn + nginx + systemd**:

```bash
# En el servidor (con repo ya clonado en /var/www/fastapi-ecommerce)
bash deploy.sh
```

`deploy.sh` ejecuta 7 fases:

1. Update + upgrade del sistema (apt-get).
2. Instalación de dependencias del SO (Python 3.11, libpq-dev, nginx, build-essential).
3. Preparación de directorios (`/var/www/fastapi-ecommerce`, `/var/log/...`).
4. Configuración del virtualenv.
5. Instalación de dependencias Python.
6. Despliegue de configs: `gunicorn.conf.py`, `nginx.conf`, `fastapi-ecommerce.service`.
7. Reload de systemd + reinicio de servicios.

Archivos relevantes:

- `gunicorn.conf.py` — workers, timeouts, log paths
- `nginx.conf` — reverse proxy a unix socket `/run/fastapi-ecommerce.sock`
- `fastapi-ecommerce.service` — unit de systemd con auto-restart

### Despliegue en plataformas managed (Heroku, Render, Railway)

```bash
# Procfile auto-detectado por Render/Heroku
# Solo configurar las variables de entorno (DATABASE_URL, SECRET_KEY, etc.)
```

---

## Estructura del proyecto

```
backend_tienda/
├── app/                          # Código de la aplicación
├── alembic/                      # Migraciones
│   ├── env.py
│   ├── script.py.mako
│   └── versions/
├── tests/                        # Suite por dominio
├── alembic.ini                   # Configuración Alembic
├── deploy.sh                     # Script de despliegue Ubuntu
├── nginx.conf                    # Reverse proxy
├── gunicorn.conf.py              # Config WSGI server
├── fastapi-ecommerce.service     # Unit systemd
├── pytest.ini
├── requirements.txt
├── .env.example
└── README.md
```

---

## Mejoras pendientes (deuda técnica reconocida)

- **CORS específico**: `allow_origins=["*"]` en development; en producción restringir a dominios concretos.
- **Rate limiting** (slowapi o nginx-level) para endpoints públicos como `/auth/login`.
- **Logs estructurados** en JSON para consumo por Loki/Datadog/CloudWatch.
- **Async DB** con `asyncpg` y SQLAlchemy 2.0 async sessions para escalar bajo carga.
- **CI/CD con GitHub Actions** que corra los tests en cada PR antes de mergear.
- **Health check endpoints** (`/health/live`, `/health/ready`) compatibles con Kubernetes.
- **Containerización**: agregar `Dockerfile` + `docker-compose.yml` para entorno local reproducible.
- **Secrets management**: hoy `.env`; en producción real, usar AWS Secrets Manager / Vault.

---

## Frontend

UI complementaria: [front_rosaline](https://github.com/jbeleno/front_rosaline) — React 19 + Supabase + Zustand + Playwright.

---

## Licencia

Proyecto académico — Universidad Surcolombiana (USCO). MIT-style para fines educativos.
