from datetime import datetime
from typing import Annotated, Self

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from ..catalogo.esquemas import Producto
from ..clientes.esquemas import Cliente
from .modelos import ACTIVO

# null se admite y equivale a "activo"
Estado = Annotated[
    Annotated[str, Field(pattern="^(activo|inactivo|completado)$")] | None,
    AfterValidator(lambda estado: estado or ACTIVO),
]


class CarritoBase(BaseModel):
    id_cliente: int = Field(gt=0, description="ID del cliente")
    estado: Estado = ACTIVO


class CarritoCreate(CarritoBase):
    model_config = ConfigDict(json_schema_extra={"example": {"id_cliente": 1, "estado": "activo"}})


class Carrito(CarritoBase):
    model_config = ConfigDict(from_attributes=True)

    id_carrito: int
    fecha_creacion: datetime
    cliente: Cliente


class DetalleCarritoBase(BaseModel):
    id_carrito: int = Field(gt=0, description="ID del carrito")
    id_producto: int = Field(gt=0, description="ID del producto")
    cantidad: int = Field(gt=0, le=1000, description="Cantidad del producto")


class DetalleCarritoCreate(DetalleCarritoBase):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id_carrito": 1,
                "id_producto": 1,
                "cantidad": 2,
                "precio_unitario": 25.99,
                "subtotal": 51.98,
            }
        }
    )

    precio_unitario: float | None = Field(default=None, description="Ignorado: lo calcula el servidor")
    subtotal: float | None = Field(default=None, description="Ignorado: lo calcula el servidor")


class DetalleCarrito(DetalleCarritoBase):
    model_config = ConfigDict(from_attributes=True)

    precio_unitario: float
    subtotal: float
    id_detalle_carrito: int
    carrito: Carrito
    producto: Producto

    @model_validator(mode="after")
    def _precio_vigente(self) -> Self:
        # Un carrito abierto se cobra al precio de hoy, no al de cuando se añadió
        if self.carrito.estado == ACTIVO:
            self.precio_unitario = self.producto.precio
            self.subtotal = round(self.cantidad * self.producto.precio, 2)
        return self
