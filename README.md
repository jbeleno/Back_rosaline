# Back_rosaline

Backend de e-commerce con FastAPI, JWT, Alembic, auditoría automática y pipeline de despliegue completo (gunicorn + nginx + systemd) para Ubuntu.

> El código y la documentación viven en [`backend_tienda/`](./backend_tienda).
>
> 📖 **Ver el README completo:** [backend_tienda/README.md](./backend_tienda/README.md)

---

## Estructura del repositorio

```
Back_rosaline/
└── backend_tienda/          # Aplicación FastAPI completa
    ├── app/
    ├── alembic/
    ├── tests/
    ├── deploy.sh
    ├── nginx.conf
    ├── gunicorn.conf.py
    ├── fastapi-ecommerce.service
    ├── requirements.txt
    └── README.md            # ← Documentación detallada
```

## Quick start

```bash
cd backend_tienda
cp .env.example .env
# Editar .env con DATABASE_URL y SECRET_KEY
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload
```

## Frontend

UI complementaria: [front_rosaline](https://github.com/jbeleno/front_rosaline).

## Licencia

Proyecto académico — Universidad Surcolombiana (USCO).
