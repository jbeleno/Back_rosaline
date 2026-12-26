"""Lo que la tienda le pide a quien cobra, sea PayPal o su simulación."""

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from typing import Protocol


class PasarelaNoDisponible(Exception):
    """No se sabe si la operación se hizo: hay que volver a preguntar."""


class CobroRechazado(Exception):
    """No se ha cobrado nada y quien paga puede probar con otro medio."""

    def __init__(self, detalle: str, *, orden_cerrada: bool = False):
        super().__init__(detalle)
        self.orden_cerrada = orden_cerrada
        """La orden ya no admite otro intento: hace falta una nueva."""


class Situacion(StrEnum):
    sin_cobrar = "sin_cobrar"
    no_existe = "no_existe"
    """PayPal no encuentra la orden: caducó, o es demasiado antigua."""
    retenido = "retenido"
    cobrado = "cobrado"


@dataclass(frozen=True, slots=True)
class Cobro:
    situacion: Situacion
    captura: str | None = None
    monto: Decimal | None = None
    moneda: str | None = None


class Pasarela(Protocol):
    """`clave` identifica un intento: repetirlo con la misma no lo hace dos veces."""

    def crear_orden(self, referencia: str, monto: Decimal, moneda: str, clave: str) -> str: ...

    def capturar(self, orden: str, clave: str) -> Cobro: ...

    def consultar(self, orden: str) -> Cobro: ...
