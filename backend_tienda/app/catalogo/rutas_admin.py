"""El catálogo, visto por la administración."""

from collections.abc import Sequence
from typing import Annotated, Any

from fastapi import APIRouter, Query, UploadFile, status

from ..nucleo.base_datos import Sesion
from ..nucleo.errores import ErrorDeNegocio
from ..nucleo.paginacion import Listado, Pagina
from ..nucleo.tipos import UNA_LINEA, Id
from ..usuarios.identidad import Admin
from . import consultas, imagenes, modelos, servicio
from .esquemas import CambioDeExistencias, Categoria, DatosCategoria, DatosProducto, Producto, ProductoNuevo

rutas = APIRouter(prefix="/admin", tags=["Administración: catálogo"])

CREADO = status.HTTP_201_CREATED
SIN_CONTENIDO = status.HTTP_204_NO_CONTENT


@rutas.get("/categorias", summary="Todas las categorías", response_model=list[Categoria])
def categorias(_: Admin, db: Sesion) -> Sequence[modelos.Categoria]:
    return consultas.categorias(db, solo_activas=False)


@rutas.post("/categorias", status_code=CREADO, summary="Crear una categoría", response_model=Categoria)
def crear_categoria(datos: DatosCategoria, _: Admin, db: Sesion) -> modelos.Categoria:
    return servicio.guardar_categoria(db, datos)


@rutas.put("/categorias/{id_categoria}", summary="Cambiar una categoría", response_model=Categoria)
def cambiar_categoria(id_categoria: Id, datos: DatosCategoria, _: Admin, db: Sesion) -> modelos.Categoria:
    return servicio.guardar_categoria(db, datos, id_categoria)


@rutas.delete("/categorias/{id_categoria}", status_code=SIN_CONTENIDO, summary="Borrar una categoría vacía")
def borrar_categoria(id_categoria: Id, _: Admin, db: Sesion) -> None:
    servicio.borrar_categoria(db, id_categoria)


@rutas.get("/productos", summary="Todos los productos", response_model=Listado[Producto])
def productos(
    _: Admin,
    db: Sesion,
    pagina: Pagina,
    buscar: Annotated[str | None, Query(max_length=100, pattern=UNA_LINEA)] = None,
    id_categoria: Id | None = None,
) -> dict[str, Any]:
    return consultas.listar(db, pagina, buscar, id_categoria)


@rutas.post("/productos", status_code=CREADO, summary="Crear un producto", response_model=Producto)
def crear_producto(datos: ProductoNuevo, _: Admin, db: Sesion) -> modelos.Producto:
    return servicio.crear_producto(db, datos)


@rutas.put("/productos/{id_producto}", summary="Cambiar un producto", response_model=Producto)
def cambiar_producto(id_producto: Id, datos: DatosProducto, _: Admin, db: Sesion) -> modelos.Producto:
    return servicio.actualizar_producto(db, id_producto, datos)


@rutas.post(
    "/productos/{id_producto}/existencias", summary="Sumar o restar existencias", response_model=Producto
)
def cambiar_existencias(
    id_producto: Id, datos: CambioDeExistencias, _: Admin, db: Sesion
) -> modelos.Producto:
    return servicio.cambiar_existencias(db, id_producto, datos.cambio)


@rutas.put("/productos/{id_producto}/imagen", summary="Poner la foto de un producto", response_model=Producto)
def poner_imagen(id_producto: Id, foto: UploadFile, _: Admin, db: Sesion) -> modelos.Producto:
    """JPG, PNG o WebP de hasta 10 MB. Se recorta en cuadrado y se guarda en varios tamaños."""
    contenido = foto.file.read(imagenes.MAX_BYTES + 1)
    if len(contenido) > imagenes.MAX_BYTES:
        raise ErrorDeNegocio("La foto pesa más de 10 MB")
    return servicio.poner_imagen(db, id_producto, contenido)


@rutas.delete("/productos/{id_producto}", status_code=SIN_CONTENIDO, summary="Borrar un producto sin ventas")
def borrar_producto(id_producto: Id, _: Admin, db: Sesion) -> None:
    servicio.borrar_producto(db, id_producto)
