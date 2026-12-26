"""Qué monedas cobra PayPal y cómo escribe sus importes."""

from decimal import Decimal

# https://developer.paypal.com/reference/currency-codes/
DE_PAYPAL = frozenset({
    "AUD", "BRL", "CAD", "CNY", "CZK", "DKK", "EUR", "HKD", "HUF", "ILS", "JPY", "MYR", "MXN",
    "TWD", "NZD", "NOK", "PHP", "PLN", "GBP", "RUB", "SGD", "SEK", "CHF", "THB", "USD",
})  # fmt: skip
SIN_DECIMALES = frozenset({"HUF", "JPY", "TWD"})


def importe(monto: Decimal, moneda: str) -> str:
    """El importe como lo pide PayPal. Falla antes que cobrar una cantidad distinta."""
    if moneda not in DE_PAYPAL:
        raise ValueError(f"PayPal no cobra en {moneda}")
    redondo = monto.quantize(Decimal("1") if moneda in SIN_DECIMALES else Decimal("0.01"))
    if redondo != monto:
        raise ValueError(f"{monto} {moneda} tiene más decimales de los que admite PayPal")
    return str(redondo)
