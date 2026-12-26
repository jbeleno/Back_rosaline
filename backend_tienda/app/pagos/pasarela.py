"""Lo que la tienda le pide a quien cobra, sea PayPal o su simulación."""

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from typing import Protocol


class PasarelaNoDisponible(Exception):
    """No se sabe si la operación se hizo: hay que volver a preguntar."""


class CobroRechazado(Exception):
    """Quien paga puede reintentarlo con otro medio; no se ha cobrado nada."""


class Situacion(StrEnum):
    sin_cobrar = "sin_cobrar"
    retenido = "retenido"
    cobrado = "cobrado"


@dataclass(frozen=True, slots=True)
class Cobro:
    situacion: Situacion
    captura: str | None = None
    monto: Decimal | None = None
    moneda: str | None = None


class Pasarela(Protocol):
    def crear_orden(self, referencia: str, monto: Decimal, moneda: str) -> str: ...

    def capturar(self, orden: str) -> Cobro: ...

    def consultar(self, orden: str) -> Cobro: ...
