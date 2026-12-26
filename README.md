# Back_rosaline

[![CI](https://github.com/jbeleno/Back_rosaline/actions/workflows/ci.yml/badge.svg)](https://github.com/jbeleno/Back_rosaline/actions/workflows/ci.yml)

API de la tienda de una pastelería: catálogo, pedidos por encargo con día y franja, reserva de existencias, pago con PayPal o al recibir y tablero del día. FastAPI, SQLAlchemy 2, PostgreSQL y Alembic.

## Probarlo

```bash
git clone https://github.com/jbeleno/Back_rosaline.git
cd Back_rosaline
docker compose up --build
```

API en http://localhost:8000/docs, con datos de ejemplo. Sin Docker, y todo lo demás: [backend_tienda/README.md](./backend_tienda/README.md). Cómo está hecho: [docs/arquitectura.md](./docs/arquitectura.md).

## Frontend

[front_rosaline](https://github.com/jbeleno/front_rosaline).

## Licencia

Proyecto académico — Universidad Surcolombiana (USCO).
