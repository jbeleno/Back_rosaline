"""El catálogo que ve todo el mundo."""

from collections.abc import Sequence

from fastapi import APIRouter, Response

from ..nucleo.base_datos import Sesion
from ..nucleo.tipos import Id
from . import consultas, modelos
from .esquemas import Categoria, Producto

rutas = APIRouter(tags=["Catálogo"])

# Un pedido comprueba precio y existencias en el servidor: medio minuto de retraso no vende de más
CACHE = "public, max-age=30, stale-while-revalidate=300"


@rutas.get("/categorias", summary="Categorías a la venta", response_model=list[Categoria])
def categorias(db: Sesion, respuesta: Response) -> Sequence[modelos.Categoria]:
    respuesta.headers["Cache-Control"] = CACHE
    return consultas.categorias(db, solo_activas=True)


@rutas.get("/productos", summary="Productos a la venta", response_model=list[Producto])
def productos(db: Sesion, respuesta: Response) -> Sequence[modelos.Producto]:
    respuesta.headers["Cache-Control"] = CACHE
    return consultas.en_venta(db)


@rutas.get("/productos/{id_producto}", summary="Un producto a la venta", response_model=Producto)
def producto(id_producto: Id, db: Sesion, respuesta: Response) -> modelos.Producto:
    respuesta.headers["Cache-Control"] = CACHE
    return consultas.producto_en_venta(db, id_producto)
