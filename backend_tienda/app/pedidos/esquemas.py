from datetime import date, datetime, time
from typing import Annotated, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..carritos.esquemas import Linea
from ..nucleo.mensajes import DatoIncorrecto
from ..nucleo.tipos import Correo, Dinero, Indicaciones, Opcional, Telefono, linea, parrafo
from ..pagos.modelos import MetodoPago
from .modelos import EstadoPedido, Modalidad

Nota = Annotated[Annotated[str, parrafo(300, minimo=0)] | None, Opcional]


class Compra(BaseModel):
    clave: UUID = Field(
        description="La genera el navegador una vez por compra: repetirla no crea otro pedido"
    )
    lineas: Annotated[list[Linea], Field(min_length=1, max_length=50)]
    nombre: Annotated[str, linea(255)]
    correo: Correo
    telefono: Telefono
    modalidad: Modalidad
    direccion: Annotated[Annotated[str, linea(255, minimo=0)] | None, Opcional] = None
    indicaciones: Indicaciones = None
    nota: Nota = None
    entrega_fecha: date
    entrega_desde: time
    metodo_pago: MetodoPago
    total_esperado: Dinero = Field(
        description="Lo que vio quien compra; si ya no es ese, no se crea el pedido"
    )

    @model_validator(mode="after")
    def _coherente(self) -> Self:
        if self.modalidad == Modalidad.domicilio and not self.direccion:
            raise DatoIncorrecto("Falta la dirección de entrega")
        productos = [linea.id_producto for linea in self.lineas]
        if len(set(productos)) != len(productos):
            raise DatoIncorrecto("Hay un producto repetido")
        return self


class LineaPedido(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_producto: int
    nombre: str
    cantidad: int
    precio_unitario: Dinero
    subtotal: Dinero


class PedidoEnLista(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    codigo: str
    estado: EstadoPedido
    fecha_pedido: datetime
    modalidad: Modalidad
    entrega_fecha: date | None
    entrega_desde: time | None
    entrega_hasta: time | None
    metodo_pago: MetodoPago
    moneda: str
    total: Dinero
    pagado: bool
    lineas: list[LineaPedido]


class PedidoDeTienda(PedidoEnLista):
    nombre: str
    telefono: str | None
    direccion: str | None
    nota: str | None
    por_revisar: bool
    por_devolver: bool


class CambioDeEstado(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    estado: EstadoPedido
    fecha: datetime
    nota: str | None


class Contacto(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    nombre: str
    correo: str | None
    telefono: str | None
    direccion: str | None
    indicaciones: str | None
    nota: str | None


class Pedido(PedidoEnLista):
    subtotal: Dinero
    costo_envio: Dinero
    reserva_expira: datetime | None
    cancelable: bool
    por_devolver: bool
    historial: list[CambioDeEstado]
    contacto: Contacto | None = Field(None, description="Solo para quien compró con su cuenta y la tienda")


class OrdenDePago(BaseModel):
    orden: str


class NuevoEstado(BaseModel):
    estado: EstadoPedido
    nota: Nota = Field(None, description="Se queda en el historial del pedido: la ve quien compró")


class PorHornear(BaseModel):
    id_producto: int
    nombre: str
    cantidad: int
    faltan: int = Field(description="Las de pedidos que todavía no están listos")


class Tablero(BaseModel):
    fecha: date
    cerrado: bool
    pedidos: list[PedidoDeTienda]
    hornear: list[PorHornear]
    por_cobrar: Dinero
    moneda: str
    atrasados: int = Field(description="Pedidos de días anteriores sin entregar")
    por_revisar: int = Field(description="Pagos retenidos o que no cuadran")
    por_devolver: int = Field(description="Cancelados que PayPal cobró")


class Tienda(BaseModel):
    moneda: str
    pago_en_linea: bool
    pago_simulado: bool
    paypal_client_id: str | None
    pago_al_recibir: bool
    costo_domicilio: Dinero
    reserva_minutos: int
