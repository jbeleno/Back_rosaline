"""Comprar y seguir un pedido. Con cuenta o sin ella."""

from typing import Annotated, Any

from fastapi import APIRouter, BackgroundTasks, Query, Response, status
from sqlalchemy.orm import Session

from ..agenda.calendario import Dia as DiaAbierto
from ..agenda.esquemas import Dia
from ..nucleo.ajustes import ajustes
from ..nucleo.base_datos import Sesion
from ..nucleo.errores import SinPermiso
from ..nucleo.paginacion import Listado, Pagina
from ..pagos import servicio as pagos
from ..usuarios import intentos
from ..usuarios.identidad import Identidad, Ip, Quien, QuizasQuien
from . import cobro, compra, consultas, correos, entrega, modelos
from .esquemas import Compra, Contacto, OrdenDePago, Pedido, PedidoEnLista, Tienda

rutas = APIRouter(tags=["Pedidos"])


@rutas.get("/tienda", summary="Moneda, formas de pago y costes")
def tienda(respuesta: Response) -> Tienda:
    respuesta.headers["Cache-Control"] = "public, max-age=60"
    conf = ajustes()
    en_linea = pagos.pasarela() is not None
    return Tienda(
        moneda=conf.moneda,
        pago_en_linea=en_linea,
        pago_simulado=pagos.es_simulada(),
        paypal_client_id=conf.paypal_client_id if en_linea else None,
        pago_al_recibir=conf.pago_al_recibir,
        costo_domicilio=conf.costo_domicilio,
        reserva_minutos=conf.reserva_minutos,
    )


@rutas.get("/entregas", summary="Días y franjas en que se puede entregar", response_model=list[Dia])
def entregas(
    db: Sesion,
    dias_antelacion: Annotated[int, Query(ge=0, le=30, description="La mayor de los productos pedidos")] = 0,
) -> list[DiaAbierto]:
    return entrega.disponibilidad(db, dias_antelacion)


def _completo(db: Session, codigo: str, quien: Identidad | None, *, recien_comprado: bool = False) -> Pedido:
    encontrado = consultas.por_codigo(db, codigo)
    pedido = Pedido.model_validate(encontrado)
    if recien_comprado or (quien and quien.es_admin) or consultas.es_suyo(db, encontrado, quien):
        pedido.contacto = Contacto.model_validate(encontrado)
    return pedido


def _avisar(pedido: modelos.Pedido, despues: BackgroundTasks) -> None:
    if mensaje := correos.de_estado(pedido):
        despues.add_task(correos.enviar, mensaje)


def _limitar(db: Session, ip: str) -> None:
    """Pagar y cancelar preguntan a PayPal: cada petición ocupa una conexión mientras contesta."""
    intentos.contar(db, f"pago:{intentos.red(ip)}", 60, intentos.CUARTO_DE_HORA)


@rutas.post("/pedidos", status_code=status.HTTP_201_CREATED, summary="Hacer un pedido")
def comprar(datos: Compra, quien: QuizasQuien, ip: Ip, db: Sesion, despues: BackgroundTasks) -> Pedido:
    """
    Reserva las existencias y la franja, y congela los precios. No cobra.

    Si se paga en línea queda `pendiente` hasta `reserva_expira`; si se paga al recibirlo, `confirmado`.
    Un 409 lleva `motivo`: `existencias` (con `problemas`), `precio` o `entrega`.
    """
    intentos.contar(db, f"pedido:{intentos.red(ip)}", 30, intentos.HORA)
    pedido, es_nuevo = compra.crear(db, datos, quien)
    if es_nuevo:
        _avisar(pedido, despues)
    return _completo(db, pedido.codigo, quien, recien_comprado=True)


@rutas.get("/pedidos", summary="Mis pedidos", response_model=Listado[PedidoEnLista])
def mis_pedidos(quien: Quien, db: Sesion, pagina: Pagina) -> dict[str, Any]:
    """Incluye los que se hicieron sin cuenta con el mismo correo."""
    return consultas.de_cuenta(db, quien, pagina)


@rutas.get("/pedidos/{codigo}", summary="Seguir un pedido")
def seguir(codigo: str, quien: QuizasQuien, db: Sesion) -> Pedido:
    """Basta con el código. Los datos de contacto solo los ve quien compró, con su cuenta, y la tienda."""
    return _completo(db, codigo, quien)


@rutas.post("/pedidos/{codigo}/cancelar", summary="Cancelar un pedido sin pagar")
def cancelar(codigo: str, quien: QuizasQuien, ip: Ip, db: Sesion, despues: BackgroundTasks) -> Pedido:
    """Si PayPal ya lo había cobrado no se cancela: devuelve el pedido, que sigue adelante."""
    _limitar(db, ip)
    pedido = consultas.por_codigo(db, codigo)
    if pedido.id_cliente is not None and not consultas.es_suyo(db, pedido, quien):
        raise SinPermiso("Entra en la cuenta con la que lo compraste para cancelarlo")
    pedido, hay_noticia = cobro.cancelar(db, codigo, quien.id_usuario if quien else None)
    if hay_noticia:
        _avisar(pedido, despues)
    return _completo(db, codigo, quien)


@rutas.post("/pedidos/{codigo}/paypal", summary="Empezar a pagar con PayPal")
def abrir_orden(codigo: str, ip: Ip, db: Sesion) -> OrdenDePago:
    """El importe lo pone el servidor, no el navegador."""
    _limitar(db, ip)
    return OrdenDePago(orden=cobro.abrir_orden(db, codigo))


@rutas.post("/pedidos/{codigo}/paypal/captura", summary="Cobrar lo que se aprobó en PayPal")
def capturar(codigo: str, quien: QuizasQuien, ip: Ip, db: Sesion, despues: BackgroundTasks) -> Pedido:
    """
    Se puede repetir sin cobrar dos veces.

    402 si PayPal no aceptó el pago: con `motivo` `rechazado` se reintenta sobre la misma orden y con
    `otra_orden` hay que pedir una nueva. 409 con `motivo` `en_curso` si ya se está cobrando.
    """
    _limitar(db, ip)
    pedido, recien_cobrado = cobro.capturar(db, codigo)
    if recien_cobrado:
        _avisar(pedido, despues)
    return _completo(db, codigo, quien)
