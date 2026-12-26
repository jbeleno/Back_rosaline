from fastapi import APIRouter
from sqlalchemy import text

from .base_datos import Sesion

rutas = APIRouter(tags=["Sistema"])


@rutas.get("/", summary="Qué servicio es este")
def raiz() -> dict[str, str]:
    return {"servicio": "Rosaline Bakery", "documentacion": "/docs", "salud": "/health"}


@rutas.get("/health", summary="Responde si la API y su base de datos están en marcha")
def salud(db: Sesion) -> dict[str, str]:
    db.execute(text("SELECT 1"))
    return {"estado": "ok"}
