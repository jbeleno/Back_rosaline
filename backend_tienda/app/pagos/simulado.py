"""Una pasarela que siempre cobra: recorre la compra entera sin cuenta de PayPal. Solo en desarrollo."""

from decimal import Decimal

from .pasarela import Cobro, Situacion

PREFIJO = "SIMULADA"


class PayPalSimulado:
    def crear_orden(self, referencia: str, monto: Decimal, moneda: str, clave: str) -> str:  # noqa: ARG002
        return f"{PREFIJO}-{referencia}-{monto}-{moneda}"

    def capturar(self, orden: str, clave: str) -> Cobro:  # noqa: ARG002
        _, referencia, monto, moneda = orden.split("-")
        return Cobro(Situacion.cobrado, f"{PREFIJO}-{referencia}", Decimal(monto), moneda)

    def consultar(self, orden: str) -> Cobro:  # noqa: ARG002
        return Cobro(Situacion.sin_cobrar)
