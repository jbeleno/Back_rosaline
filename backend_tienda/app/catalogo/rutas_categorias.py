from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Path, status

from ..nucleo.base_datos import Sesion
from ..nucleo.borrado import borrar
from ..nucleo.paginacion import Pagina
from ..usuarios.identidad import Admin
from . import consultas, modelos, servicio
from .esquemas import Categoria, CategoriaCreate

rutas = APIRouter(prefix="/categorias", tags=["Categorías"])

IdCategoria = Annotated[int, Path(description="ID de la categoría")]


@rutas.post(
    "/",
    summary="Crear categoría",
    response_model=Categoria,
    status_code=status.HTTP_201_CREATED,
    responses={
        201: {"description": "Categoría creada exitosamente"},
        401: {"description": "No autenticado"},
        403: {"description": "Solo administradores"},
    },
)
def crear_categoria(categoria: CategoriaCreate, _: Admin, db: Sesion) -> modelos.Categoria:
    """
    Crea una nueva categoría de productos.

    **Solo accesible para administradores.**
    """
    return servicio.crear_categoria(db, categoria)


@rutas.get(
    "/",
    summary="Listar categorías",
    response_model=list[Categoria],
    description="Endpoint público. No requiere autenticación.",
)
def listar_categorias(db: Sesion, pagina: Pagina) -> Sequence[modelos.Categoria]:
    return consultas.categorias(db, pagina)


@rutas.get(
    "/{categoria_id}",
    summary="Obtener categoría por ID",
    response_model=Categoria,
    description="Endpoint público. No requiere autenticación.",
    responses={200: {"description": "Categoría encontrada"}, 404: {"description": "Categoría no encontrada"}},
)
def obtener_categoria(categoria_id: IdCategoria, db: Sesion) -> modelos.Categoria:
    return consultas.categoria(db, categoria_id)


@rutas.put("/{categoria_id}", summary="Actualizar categoría", response_model=Categoria)
def actualizar_categoria(
    categoria_id: int, categoria: CategoriaCreate, _: Admin, db: Sesion
) -> modelos.Categoria:
    """Actualizar categoría. Solo accesible para administradores."""
    return servicio.actualizar_categoria(db, categoria_id, categoria)


@rutas.delete("/{categoria_id}", summary="Eliminar categoría", response_model=Categoria)
def eliminar_categoria(categoria_id: int, _: Admin, db: Sesion) -> Categoria:
    """Eliminar categoría. Solo accesible para administradores."""
    return borrar(db, consultas.categoria(db, categoria_id), Categoria)
