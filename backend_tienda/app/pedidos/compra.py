"""Crear un pedido: todo o nada, y sin cobrar todavía."""

import secrets
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..clientes import consultas as clientes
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


def _repetido(db: Session, compra: Compra) -> Pedido | None:
    return db.scalar(select(Pedido).where(Pedido.clave == compra.clave))


def _exigir_forma_de_pago(db: Session, compra: Compra) -> None:
    if compra.metodo_pago == MetodoPago.paypal:
        if pagos.pasarela() is None:
            raise ErrorDeNegocio(pagos.SIN_PAYPAL)
        return
    if not ajustes().pago_al_recibir or compra.metodo_pago != MetodoPago.efectivo:
        raise ErrorDeNegocio("La tienda no admite esa forma de pago")
    sin_pagar = db.scalar(
        select(func.count()).where(
            func.lower(Pedido.correo) == compra.correo.lower(),
            Pedido.metodo_pago == MetodoPago.efectivo,
            Pedido.estado.not_in(consultas.CERRADOS),
        )
    )
    if sin_pagar is not None and sin_pagar >= SIN_PAGAR_A_LA_VEZ:
        raise ErrorDeNegocio(
            f"Ya tienes {sin_pagar} pedidos por pagar al recibirlos. Recoge alguno o paga este en línea."
        )


def crear(db: Session, compra: Compra, quien: Identidad | None) -> tuple[Pedido, bool]:
    """El pedido, y si es nuevo o es el que ya se creó con esa misma clave."""
    if ya_creado := _repetido(db, compra):
        return ya_creado, False
    _exigir_forma_de_pago(db, compra)

    cantidades = {linea.id_producto: linea.cantidad for linea in compra.lineas}
    productos = existencias.bloquear(db, cantidades)
    # Un doble clic espera en el bloqueo anterior: al salir, el pedido ya puede existir
    if ya_creado := _repetido(db, compra):
        return ya_creado, False

    antelacion = max(producto.dias_antelacion for producto in productos.values())
    hasta = entrega.reservar_hueco(db, compra.entrega_fecha, compra.entrega_desde, antelacion)

    a_domicilio = compra.modalidad == Modalidad.domicilio
    costo_envio = ajustes().costo_domicilio if a_domicilio else Decimal(0)
    subtotal = sum((productos[id_].precio * cantidad for id_, cantidad in cantidades.items()), Decimal(0))
    if subtotal + costo_envio != compra.total_esperado:
        raise Conflicto("Algún precio ha cambiado. Revisa el total antes de confirmar.", motivo="precio")

    cliente = clientes.de_usuario(db, quien.id_usuario) if quien else None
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
    if en_linea:
        estados.anotar(db, pedido, EstadoPedido.pendiente, None, None)
    else:
        estados.confirmar(db, pedido)
    db.commit()
    return pedido, True
