from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Path, status

from ..nucleo.base_datos import Sesion
from ..nucleo.borrado import borrar
from ..nucleo.paginacion import Pagina
from ..usuarios.identidad import Admin
from . import consultas, modelos, servicio
from .esquemas import Producto, ProductoCreate

rutas = APIRouter(tags=["Productos"])


@rutas.post(
    "/productos/",
    summary="Crear producto",
    response_model=Producto,
    status_code=status.HTTP_201_CREATED,
    responses={
        201: {"description": "Producto creado exitosamente"},
        401: {"description": "No autenticado"},
        403: {"description": "Solo administradores"},
    },
)
def crear_producto(producto: ProductoCreate, _: Admin, db: Sesion) -> modelos.Producto:
    """
    Crea un nuevo producto en el catálogo.

    **Solo accesible para administradores.**
    """
    return servicio.crear_producto(db, producto)


@rutas.get(
    "/productos/",
    summary="Listar productos",
    response_model=list[Producto],
    description="Endpoint público. No requiere autenticación.",
)
def listar_productos(db: Sesion, pagina: Pagina) -> Sequence[modelos.Producto]:
    return consultas.productos(db, pagina)


@rutas.get(
    "/productos/{producto_id}",
    summary="Obtener producto por ID",
    response_model=Producto,
    description="Endpoint público. No requiere autenticación.",
    responses={200: {"description": "Producto encontrado"}, 404: {"description": "Producto no encontrado"}},
)
def obtener_producto(
    producto_id: Annotated[int, Path(description="ID del producto")], db: Sesion
) -> modelos.Producto:
    return consultas.producto(db, producto_id)


@rutas.get(
    "/categorias/{categoria_id}/productos",
    summary="Obtener productos por categoría",
    response_model=list[Producto],
    description="Endpoint público. No requiere autenticación.",
    responses={
        200: {"description": "Lista de productos de la categoría"},
        404: {"description": "Categoría no encontrada"},
    },
)
def productos_de_categoria(
    categoria_id: Annotated[int, Path(description="ID de la categoría")], db: Sesion
) -> Sequence[modelos.Producto]:
    return consultas.productos_de_categoria(db, categoria_id)


@rutas.put("/productos/{producto_id}", summary="Actualizar producto", response_model=Producto)
def actualizar_producto(producto_id: int, producto: ProductoCreate, _: Admin, db: Sesion) -> modelos.Producto:
    """Actualizar producto. Solo accesible para administradores."""
    return servicio.actualizar_producto(db, producto_id, producto)


@rutas.delete("/productos/{id}", summary="Eliminar producto")
def eliminar_producto(id: int, _: Admin, db: Sesion):  # type: ignore[no-untyped-def]  # noqa: A002
    """Eliminar producto. Solo accesible para administradores."""
    borrar(db, consultas.producto(db, id), Producto)
    return {"mensaje": "Producto eliminado correctamente"}
