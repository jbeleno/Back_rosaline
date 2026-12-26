"""
Verificación de pagos contra la API de órdenes de PayPal.

Solo se activa con PAYPAL_CLIENT_ID y PAYPAL_CLIENT_SECRET; PAYPAL_API_URL apunta
al sandbox mientras no se indique otra cosa.
"""

import base64
import json
import os
import re
import urllib.error
import urllib.request
from decimal import Decimal

MONEDA = "USD"
PATRON_ORDEN = r"^[A-Za-z0-9-]{1,64}$"


class PayPalNoDisponible(Exception):
    pass


def configurado() -> bool:
    return bool(os.getenv("PAYPAL_CLIENT_ID") and os.getenv("PAYPAL_CLIENT_SECRET"))


def _pedir(ruta: str, cabeceras: dict, datos: bytes | None = None) -> dict:
    base = os.getenv("PAYPAL_API_URL", "https://api-m.sandbox.paypal.com")
    peticion = urllib.request.Request(f"{base}{ruta}", data=datos, headers=cabeceras)
    with urllib.request.urlopen(peticion, timeout=15) as respuesta:
        return json.load(respuesta)


def _token() -> str:
    credenciales = f"{os.getenv('PAYPAL_CLIENT_ID')}:{os.getenv('PAYPAL_CLIENT_SECRET')}"
    return _pedir(
        "/v1/oauth2/token",
        {"Authorization": f"Basic {base64.b64encode(credenciales.encode()).decode()}"},
        b"grant_type=client_credentials",
    )["access_token"]


def verificar_orden(id_orden: str, total: Decimal) -> bool:
    """True si la orden existe y lo cobrado coincide con el total del pedido."""
    if not re.match(PATRON_ORDEN, id_orden):
        return False
    try:
        token = _token()
    except (urllib.error.URLError, OSError, ValueError, KeyError) as error:
        raise PayPalNoDisponible from error
    try:
        orden = _pedir(f"/v2/checkout/orders/{id_orden}", {"Authorization": f"Bearer {token}"})
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return False
        raise PayPalNoDisponible from error
    except (urllib.error.URLError, OSError, ValueError) as error:
        raise PayPalNoDisponible from error

    cobros = [
        cobro
        for unidad in orden.get("purchase_units", [])
        for cobro in unidad.get("payments", {}).get("captures", [])
        if cobro.get("status") == "COMPLETED" and cobro.get("amount", {}).get("currency_code") == MONEDA
    ]
    cobrado = sum((Decimal(cobro["amount"]["value"]) for cobro in cobros), Decimal("0"))
    return orden.get("status") == "COMPLETED" and cobrado == total
