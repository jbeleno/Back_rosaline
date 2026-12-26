"""Lo que se le cuenta por correo a quien compró."""

from datetime import date, time

from ..nucleo import correo
from ..nucleo.ajustes import SEMANA, ajustes
from .modelos import EstadoPedido, Modalidad, Pedido

MESES = (
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
)  # fmt: skip

type Correo = tuple[str, str, list[str]]


def _hora(hora: time) -> str:
    return f"{hora.hour % 12 or 12}:{hora:%M} {'a. m.' if hora.hour < 12 else 'p. m.'}"


def _cuando(fecha: date, desde: time, hasta: time) -> str:
    dia = f"{SEMANA[fecha.weekday()]} {fecha.day} de {MESES[fecha.month - 1]}"
    return f"{dia}, de {_hora(desde)} a {_hora(hasta)}"


def _noticia(pedido: Pedido) -> tuple[str, str] | None:
    recoge = pedido.modalidad == Modalidad.recogida
    match pedido.estado:
        case EstadoPedido.confirmado:
            return "Hemos recibido tu pedido", "Ya está en nuestra lista de horneado."
        case EstadoPedido.listo if recoge:
            return "Tu pedido está listo", "Puedes pasar a recogerlo por la Calle 50 # 3W-45, Neiva."
        case EstadoPedido.en_camino:
            return "Tu pedido va en camino", "Acaba de salir de la pastelería."
        case EstadoPedido.cancelado:
            return "Tu pedido se ha cancelado", "Si no lo esperabas, escríbenos y lo miramos."
    return None


def de_estado(pedido: Pedido) -> Correo | None:
    """
    El correo que toca por el estado en que está, listo para enviar sin volver a la base.

    No lleva nada escrito por quien compró: la dirección pudo ponerla cualquiera.
    """
    noticia = _noticia(pedido)
    if noticia is None or not pedido.correo:
        return None
    asunto, frase = noticia
    parrafos = ["Hola:", frase]
    if pedido.estado != EstadoPedido.cancelado:
        parrafos.append("\n".join(f"{linea.cantidad} × {linea.nombre}" for linea in pedido.lineas))
        if pedido.entrega_fecha and pedido.entrega_desde and pedido.entrega_hasta:
            entrega = _cuando(pedido.entrega_fecha, pedido.entrega_desde, pedido.entrega_hasta)
            parrafos.append(
                f"{'Recogida' if pedido.modalidad == Modalidad.recogida else 'Entrega'}: {entrega}"
            )
        parrafos.append(
            f"Total: {pedido.total:.2f} {pedido.moneda}{'' if pedido.pagado else ', al recibirlo'}"
        )
    parrafos.append(f"Síguelo en {ajustes().frontend_url}/pedido/{pedido.codigo}")
    return pedido.correo, f"{asunto} ({pedido.codigo})", parrafos


def enviar(mensaje: Correo) -> None:
    correo.enviar(*mensaje)
