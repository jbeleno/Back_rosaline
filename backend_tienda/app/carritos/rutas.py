from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter
from pydantic import Field

from ..nucleo.base_datos import Sesion
from ..usuarios.identidad import Quien
from . import modelos, servicio
from .esquemas import Linea

rutas = APIRouter(prefix="/carrito", tags=["Carrito"])


@rutas.get("", summary="Mi carrito", response_model=list[Linea])
def leer(quien: Quien, db: Sesion) -> Sequence[modelos.LineaCarrito]:
    """Guarda qué y cuánto; el precio es siempre el del catálogo."""
    return servicio.leer(db, quien.id_usuario)


@rutas.put("", summary="Guardar mi carrito", response_model=list[Linea])
def guardar(
    lineas: Annotated[list[Linea], Field(max_length=100)], quien: Quien, db: Sesion
) -> Sequence[modelos.LineaCarrito]:
    return servicio.reemplazar(db, quien.id_usuario, lineas)
