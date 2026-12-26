"""Crear un pedido: todo o nada, y sin cobrar todavía."""

import secrets
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from ..carritos import servicio as carritos
from ..clientes import consultas as clientes
from ..clientes.modelos import Cliente
from ..nucleo.ajustes import ajustes
from ..nucleo.errores import Conflicto, ErrorDeNegocio
from ..nucleo.reloj import ahora
from ..pagos import servicio as pagos
from ..pagos.modelos import MetodoPago
from ..usuarios.identidad import Identidad
from . import consultas, entrega, estados, existencias
from .esquemas import Compra
from .modelos import EstadoPedido, LineaPedido, Modalidad, Pedido

# Sin letras ni cifras que se confundan al dictarlo; 12 son 60 bits: el código es la llave del pedido
ALFABETO = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
SIN_PAGAR_A_LA_VEZ = 3


def _codigo() -> str:
    return "".join(secrets.choice(ALFABETO) for _ in range(12))


def _de_uno_en_uno(db: Session, *cosas: str) -> None:
    """Hasta acabar la transacción, nadie más pasa de aquí con alguna de estas mismas cosas."""
    for cosa in cosas:
        db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(cosa, 0))))


def _exigir_forma_de_pago(metodo: MetodoPago) -> None:
    if metodo == MetodoPago.paypal:
        if pagos.pasarela() is None:
            raise ErrorDeNegocio(pagos.SIN_PAYPAL)
    elif not ajustes().pago_al_recibir or metodo != MetodoPago.efectivo:
        raise ErrorDeNegocio("La tienda no admite esa forma de pago")


def _exigir_pocos_sin_pagar(db: Session, compra: Compra, cliente: Cliente | None) -> None:
    """Sin cuenta se cuenta por correo, que nadie ha comprobado: no afecta a quien tenga cuenta con él."""
    suyo = (
        Pedido.id_cliente == cliente.id_cliente
        if cliente
        else and_(Pedido.id_cliente.is_(None), func.lower(Pedido.correo) == compra.correo.lower())
    )
    al_recibir = and_(Pedido.metodo_pago == MetodoPago.efectivo, Pedido.estado.not_in(consultas.CERRADOS))
    sin_pagar = db.scalar(
        select(func.count()).where(suyo, or_(Pedido.estado == EstadoPedido.pendiente, al_recibir))
    )
    if sin_pagar is not None and sin_pagar >= SIN_PAGAR_A_LA_VEZ:
        raise ErrorDeNegocio(
            f"Ya tienes {sin_pagar} pedidos sin pagar. Paga, recoge o cancela alguno antes de hacer otro."
        )


def crear(db: Session, compra: Compra, quien: Identidad | None) -> tuple[Pedido, bool]:
    """El pedido, y si es nuevo o es el que ya se creó con esa misma clave."""
    cliente = clientes.de_usuario(db, quien.id_usuario) if quien else None
    comprador = f"cliente {cliente.id_cliente}" if cliente else f"correo {compra.correo.lower()}"
    _de_uno_en_uno(db, f"clave {compra.clave}", comprador)
    if ya_creado := db.scalar(select(Pedido).where(Pedido.clave == compra.clave)):
        return ya_creado, False
    _exigir_forma_de_pago(compra.metodo_pago)
    _exigir_pocos_sin_pagar(db, compra, cliente)

    cantidades = {linea.id_producto: linea.cantidad for linea in compra.lineas}
    productos = existencias.bloquear(db, cantidades)
    antelacion = max(producto.dias_antelacion for producto in productos.values())
    hasta = entrega.reservar_hueco(db, compra.entrega_fecha, compra.entrega_desde, antelacion)

    a_domicilio = compra.modalidad == Modalidad.domicilio
    costo_envio = ajustes().costo_domicilio if a_domicilio else Decimal(0)
    subtotal = sum((productos[id_].precio * cantidad for id_, cantidad in cantidades.items()), Decimal(0))
    if subtotal + costo_envio != compra.total_esperado:
        raise Conflicto("Algún precio ha cambiado. Revisa el total antes de confirmar.", motivo="precio")

    momento, en_linea = ahora(), compra.metodo_pago == MetodoPago.paypal
    pedido = Pedido(
        codigo=_codigo(),
        clave=compra.clave,
        id_cliente=cliente.id_cliente if cliente else None,
        fecha_pedido=momento,
        nombre=compra.nombre,
        correo=compra.correo,
        telefono=compra.telefono,
        nota=compra.nota,
        modalidad=compra.modalidad,
        direccion=compra.direccion if a_domicilio else None,
        indicaciones=compra.indicaciones if a_domicilio else None,
        entrega_fecha=compra.entrega_fecha,
        entrega_desde=compra.entrega_desde,
        entrega_hasta=hasta,
        metodo_pago=compra.metodo_pago,
        moneda=ajustes().moneda,
        subtotal=subtotal,
        costo_envio=costo_envio,
        total=subtotal + costo_envio,
        reserva_expira=momento + timedelta(minutes=ajustes().reserva_minutos) if en_linea else None,
        estado=EstadoPedido.pendiente if en_linea else EstadoPedido.confirmado,
    )
    for id_producto, cantidad in cantidades.items():
        producto = productos[id_producto]
        pedido.lineas.append(
            LineaPedido(
                id_producto=id_producto,
                nombre=producto.nombre,
                cantidad=cantidad,
                precio_unitario=producto.precio,
                descuenta_existencias=not producto.por_encargo,
            )
        )
        if not producto.por_encargo:
            producto.existencias -= cantidad
    db.add(pedido)
    db.flush()
    estados.anotar(db, pedido, EstadoPedido(pedido.estado), None, None)
    if cliente:
        carritos.quitar(db, cliente.id_usuario, cantidades)
    db.commit()
    return pedido, True
