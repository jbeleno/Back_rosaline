from pydantic import BaseModel, Field


class PagoPedidoRequest(BaseModel):
    paypal_order_id: str = Field(
        pattern=r"^[A-Za-z0-9-]{1,64}$", description="Id de la orden aprobada en PayPal"
    )


class PagoPedidoResponse(BaseModel):
    verificado: bool
    estado: str
    mensaje: str
