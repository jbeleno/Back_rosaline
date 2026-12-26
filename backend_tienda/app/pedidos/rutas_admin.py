from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, BackgroundTasks, Query
from sqlalchemy.orm import Session

from ..nucleo.base_datos import Sesion
from ..nucleo.paginacion import Listado, Pagina
from ..nucleo.reloj import hoy_en_la_tienda
from ..nucleo.tipos import UNA_LINEA
from ..usuarios.identidad import Admin
from . import cobro, consultas, correos, estados, tablero
from .esquemas import Contacto, NuevoEstado, Pedido, PedidoDeTienda, Tablero
from .modelos import Atencion, EstadoPedido

rutas = APIRouter(prefix="/admin", tags=["Administración: pedidos"])


@rutas.get("/tablero", summary="El día: qué se entrega y qué hay que hornear", response_model=Tablero)
def dia(_: Admin, db: Sesion, fecha: date | None = None) -> dict[str, Any]:
    return tablero.del_dia(db, fecha or hoy_en_la_tienda())


@rutas.get("/pedidos", summary="Todos los pedidos", response_model=Listado[PedidoDeTienda])
def listar(
    _: Admin,
    db: Sesion,
    pagina: Pagina,
    estado: EstadoPedido | None = None,
    entrega: date | None = None,
    atencion: Atencion | None = None,
    buscar: Annotated[
        str | None, Query(max_length=100, pattern=UNA_LINEA, description="Código, nombre, correo o teléfono")
    ] = None,
) -> dict[str, Any]:
    return consultas.listar(db, pagina, estado, buscar, entrega, atencion)


@rutas.put("/pedidos/{codigo}/estado", summary="Cambiar el estado de un pedido")
def cambiar_estado(
    codigo: str, datos: NuevoEstado, quien: Admin, db: Sesion, despues: BackgroundTasks
) -> Pedido:
    """
    Entregarlo lo da por cobrado; cancelarlo devuelve las existencias.

    Si estaba esperando a PayPal, antes le pregunta: 503 si no se puede saber si lo cobró, y 409 si lo
    que dice no es lo que aquí constaba.
    """
    pedido = consultas.bloquear(db, codigo)
    cobro.aclarar(db, pedido, datos.estado)
    antes = EstadoPedido(pedido.estado)
    estados.cambiar(db, pedido, datos.estado, quien.id_usuario, datos.nota)
    db.commit()
    if estados.avanza(antes, datos.estado) and (mensaje := correos.de_estado(pedido)):
        despues.add_task(correos.enviar, mensaje)
    return _completo(db, codigo)


@rutas.post("/pedidos/{codigo}/devolucion", summary="Apuntar que ya se devolvió el dinero")
def devolver(codigo: str, _: Admin, db: Sesion) -> Pedido:
    """La devolución se hace en PayPal; esto solo quita el aviso. También si se vio que no había cobro."""
    estados.apuntar_devolucion(consultas.bloquear(db, codigo))
    db.commit()
    return _completo(db, codigo)


def _completo(db: Session, codigo: str) -> Pedido:
    completo = consultas.por_codigo(db, codigo)
    respuesta = Pedido.model_validate(completo)
    respuesta.contacto = Contacto.model_validate(completo)
    return respuesta
