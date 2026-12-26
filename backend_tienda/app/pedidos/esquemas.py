from collections.abc import Callable
from datetime import datetime
from enum import StrEnum
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from ..catalogo.esquemas import Producto
from ..clientes.esquemas import Cliente
from .modelos import EstadoPedido, MetodoPago


def _uno_de(que: str, por_defecto: StrEnum) -> Callable[[str | None], str]:
    """null se admite y equivale al valor por defecto."""
    valores = [valor.value for valor in type(por_defecto)]

    def comprobar(valor: str | None) -> str:
        if valor and valor not in valores:
            raise ValueError(f"El {que} debe ser uno de: {', '.join(valores)}")
        return valor or por_defecto

    return comprobar


class PedidoBase(BaseModel):
    id_cliente: int = Field(gt=0, description="ID del cliente")
    estado: Annotated[str | None, AfterValidator(_uno_de("estado", EstadoPedido.pendiente))] = (
        EstadoPedido.pendiente
    )
    direccion_envio: Annotated[str, StringConstraints(min_length=5, max_length=500, strip_whitespace=True)]
    metodo_pago: Annotated[str | None, AfterValidator(_uno_de("método de pago", MetodoPago.paypal))] = (
        MetodoPago.paypal
    )


class PedidoCreate(PedidoBase):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id_cliente": 1,
                "estado": "pendiente",
                "direccion_envio": "Calle Principal 123, Ciudad",
                "metodo_pago": "PayPal",
            }
        }
    )


class Pedido(PedidoBase):
    model_config = ConfigDict(from_attributes=True)

    id_pedido: int
    paypal_order_id: str | None = None
    fecha_pedido: datetime
    cliente: Cliente


class DetallePedidoBase(BaseModel):
    id_pedido: int = Field(gt=0, description="ID del pedido")
    id_producto: int = Field(gt=0, description="ID del producto")
    cantidad: int = Field(gt=0, le=1000, description="Cantidad del producto")


class DetallePedidoCreate(DetallePedidoBase):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {"id_pedido": 1, "id_producto": 1, "cantidad": 2, "precio_unitario": 25.99}
        }
    )

    precio_unitario: float | None = Field(default=None, description="Ignorado: lo calcula el servidor")


class DetallePedido(DetallePedidoBase):
    model_config = ConfigDict(from_attributes=True)

    precio_unitario: float
    id_detalle: int
    subtotal: float
    pedido: Pedido
    producto: Producto
