from datetime import date
from typing import Any

from psycopg.errors import LockNotAvailable
from sqlalchemy import ColumnElement, Select, and_, func, or_, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, selectinload

from ..clientes import consultas as clientes
from ..nucleo.errores import Conflicto, NoEncontrado
from ..nucleo.paginacion import Paginacion
from ..nucleo.reloj import hoy_en_la_tienda
from ..pagos.modelos import EstadoPago, MetodoPago, Pago
from ..usuarios.identidad import Identidad
from .modelos import Atencion, EstadoPedido, Pedido

CERRADOS = (EstadoPedido.entregado, EstadoPedido.cancelado)
POR_DEVOLVER = (EstadoPago.cobrado, EstadoPago.en_revision)
NO_EXISTE = "No encontramos ese pedido. Revisa el código."
EN_CURSO = "Este pedido se está procesando. Espera unos segundos y vuelve a mirarlo."


def _uno(db: Session, codigo: str, consulta: Select[Pedido]) -> Pedido:
    encontrado = consulta.where(Pedido.codigo == codigo.upper()).execution_options(populate_existing=True)
    pedido = db.scalar(encontrado) if codigo.isalnum() else None
    if pedido is None:
        raise NoEncontrado(NO_EXISTE)
    return pedido


def por_codigo(db: Session, codigo: str) -> Pedido:
    return _uno(db, codigo, select(Pedido).options(selectinload(Pedido.historial)))


def bloquear(db: Session, codigo: str, *, esperar: bool = True) -> Pedido:
    """
    El pedido, sin que nadie más lo pueda cambiar hasta el final de la transacción.

    Quien espera ocupa una conexión: lo que puede pedir cualquiera no espera.
    """
    try:
        return _uno(db, codigo, select(Pedido).with_for_update(nowait=not esperar))
    except OperationalError as error:
        if isinstance(error.orig, LockNotAvailable):
            raise Conflicto(EN_CURSO, motivo="en_curso") from error
        raise


def es_suyo(db: Session, pedido: Pedido, quien: Identidad | None) -> bool:
    """Un pedido sin cuenta es también de quien tenga una con ese correo: está confirmado."""
    if quien is None:
        return False
    if pedido.id_cliente is None:
        return (pedido.correo or "").lower() == quien.correo.lower()
    return pedido.id_cliente == clientes.id_de_usuario(db, quien.id_usuario)


def de_cuenta(db: Session, quien: Identidad, pagina: Paginacion) -> dict[str, Any]:
    id_cliente = clientes.id_de_usuario(db, quien.id_usuario)
    sin_cuenta = Pedido.id_cliente.is_(None) & (func.lower(Pedido.correo) == quien.correo.lower())
    suyos = or_(Pedido.id_cliente == id_cliente, sin_cuenta) if id_cliente else sin_cuenta
    return pagina.listar(db, _recientes().where(suyos))


def _recientes() -> Select[Pedido]:
    return select(Pedido).order_by(Pedido.fecha_pedido.desc(), Pedido.id_pedido.desc())


def que_pide(atencion: Atencion) -> ColumnElement[bool]:
    """La condición de cada aviso. El tablero los cuenta y el listado los enseña con la misma."""
    match atencion:
        case Atencion.atrasados:
            abiertos = Pedido.estado.not_in((*CERRADOS, EstadoPedido.pendiente))
            # Los que vienen de la versión 1 no tienen día: también hay que mirarlos
            sin_salir = or_(Pedido.entrega_fecha < hoy_en_la_tienda(), Pedido.entrega_fecha.is_(None))
            return and_(sin_salir, abiertos)
        case Atencion.por_revisar:
            en_revision = Pedido.pagos.any(Pago.estado == EstadoPago.en_revision)
            return and_(Pedido.estado == EstadoPedido.pendiente, en_revision)
        case Atencion.por_devolver:
            cobrado = Pedido.pagos.any(and_(Pago.metodo == MetodoPago.paypal, Pago.estado.in_(POR_DEVOLVER)))
            return and_(Pedido.estado == EstadoPedido.cancelado, cobrado)


def listar(
    db: Session,
    pagina: Paginacion,
    estado: EstadoPedido | None,
    buscar: str | None,
    entrega: date | None,
    atencion: Atencion | None,
) -> dict[str, Any]:
    consulta = _recientes()
    if atencion:
        consulta = consulta.where(que_pide(atencion))
    if estado:
        consulta = consulta.where(Pedido.estado == estado)
    if entrega:
        consulta = consulta.where(Pedido.entrega_fecha == entrega)
    if buscar and (texto := buscar.strip()):
        consulta = consulta.where(
            or_(
                Pedido.codigo == texto.upper(),
                Pedido.nombre.icontains(texto, autoescape=True),
                Pedido.correo.icontains(texto, autoescape=True),
                Pedido.telefono.contains(texto, autoescape=True),
            )
        )
    return pagina.listar(db, consulta)
