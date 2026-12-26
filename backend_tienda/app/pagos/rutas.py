from typing import Annotated

from fastapi import APIRouter, Path, Response, status

from ..nucleo.base_datos import Sesion
from ..pedidos.modelos import EstadoPedido
from ..usuarios.identidad import Quien
from . import servicio
from .esquemas import PagoPedidoRequest, PagoPedidoResponse

rutas = APIRouter(tags=["Pedidos"])


@rutas.post(
    "/pedidos/{pedido_id}/pago",
    summary="Verificar el pago de un pedido con PayPal",
    response_model=PagoPedidoResponse,
    responses={
        200: {"description": "Pago verificado"},
        202: {"description": "Pago pendiente de verificación"},
        400: {"description": "La orden no corresponde al pedido"},
        409: {"description": "La orden ya se usó en otro pedido"},
    },
)
def pagar_pedido(
    pago: PagoPedidoRequest,
    response: Response,
    pedido_id: Annotated[int, Path(description="ID del pedido")],
    quien: Quien,
    db: Sesion,
) -> PagoPedidoResponse:
    pedido = servicio.pagar(db, pedido_id, pago.paypal_order_id, quien)
    verificado = pedido.estado == EstadoPedido.pago_confirmado
    if not verificado:
        response.status_code = status.HTTP_202_ACCEPTED
    return PagoPedidoResponse(
        verificado=verificado,
        estado=pedido.estado,
        mensaje="Pago verificado" if verificado else "Pago pendiente de verificación",
    )
