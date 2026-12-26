from collections.abc import Sequence

from fastapi import APIRouter, status

from ..catalogo.esquemas import Producto as ProductoEsquema
from ..catalogo.modelos import Producto
from ..clientes import consultas as clientes
from ..nucleo.base_datos import Sesion
from ..nucleo.borrado import borrar
from ..nucleo.errores import SinPermiso
from ..nucleo.paginacion import Pagina
from ..usuarios.identidad import Admin, Quien
from . import consultas, modelos, servicio
from .esquemas import Carrito, CarritoCreate

rutas = APIRouter(tags=["Carritos"])


@rutas.post(
    "/carritos/",
    summary="Crear carrito",
    response_model=Carrito,
    status_code=status.HTTP_201_CREATED,
    responses={
        201: {"description": "Carrito creado exitosamente"},
        403: {"description": "Solo puedes crear carritos para tu propia cuenta"},
        401: {"description": "No autenticado"},
    },
)
def crear_carrito(carrito: CarritoCreate, quien: Quien, db: Sesion) -> modelos.Carrito:
    """
    Crea un nuevo carrito de compra.

    - Los clientes solo pueden crear carritos para sí mismos.
    - Los administradores pueden crear carritos para cualquier cliente.
    """
    clientes.exigir_propio(db, carrito.id_cliente, quien, "Solo puedes crear carritos para tu propia cuenta")
    return servicio.crear(db, carrito)


@rutas.get("/carritos/", summary="Listar carritos", response_model=list[Carrito])
def listar_carritos(_: Admin, db: Sesion, pagina: Pagina) -> Sequence[modelos.Carrito]:
    """Listar todos los carritos. Solo accesible para administradores."""
    return consultas.listar(db, pagina)


@rutas.get(
    "/clientes/{cliente_id}/carritos", summary="Obtener carritos de un cliente", response_model=list[Carrito]
)
def carritos_de_cliente(cliente_id: int, quien: Quien, db: Sesion) -> Sequence[modelos.Carrito]:
    """
    Obtener carritos de un cliente.
    Los clientes solo pueden ver sus propios carritos.
    Los administradores pueden ver carritos de cualquier cliente.
    """
    clientes.exigir_propio(db, cliente_id, quien, "Solo puedes ver tus propios carritos")
    return consultas.de_cliente(db, cliente_id)


@rutas.put("/carritos/{carrito_id}", summary="Actualizar carrito", response_model=Carrito)
def actualizar_carrito(carrito_id: int, carrito: CarritoCreate, quien: Quien, db: Sesion) -> modelos.Carrito:
    """
    Actualizar carrito. Los clientes solo pueden actualizar sus propios carritos.
    Los administradores pueden actualizar cualquier carrito.
    """
    actual = consultas.obtener(db, carrito_id)
    quien.exigir_propiedad(actual.cliente.id_usuario, "Solo puedes actualizar tus propios carritos")
    if not quien.es_admin and carrito.id_cliente != actual.id_cliente:
        raise SinPermiso("No puedes mover un carrito a otro cliente")
    return servicio.actualizar(db, actual, carrito)


@rutas.delete("/carritos/{carrito_id}", summary="Eliminar carrito", response_model=Carrito)
def eliminar_carrito(carrito_id: int, quien: Quien, db: Sesion) -> Carrito:
    """
    Eliminar carrito. Los clientes solo pueden eliminar sus propios carritos.
    Los administradores pueden eliminar cualquier carrito.
    """
    carrito = consultas.obtener(db, carrito_id)
    quien.exigir_propiedad(carrito.cliente.id_usuario, "Solo puedes eliminar tus propios carritos")
    return borrar(db, carrito, Carrito)


@rutas.get(
    "/carritos/{carrito_id}/productos",
    summary="Obtener productos de un carrito",
    response_model=list[ProductoEsquema],
)
def productos_de_carrito(carrito_id: int, quien: Quien, db: Sesion) -> Sequence[Producto]:
    """
    Obtiene los productos de un carrito específico.
    Los clientes solo pueden ver productos de sus propios carritos.
    Los administradores pueden ver productos de cualquier carrito.
    """
    consultas.exigir_propio(db, carrito_id, quien, "Solo puedes ver productos de tus propios carritos")
    return consultas.productos(db, carrito_id)
