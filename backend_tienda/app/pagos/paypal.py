"""Cliente de la API de órdenes de PayPal."""

import base64
import json
import urllib.error
import urllib.request
from decimal import Decimal
from typing import Any

from ..nucleo.ajustes import ajustes

MONEDA = "USD"


class PayPalNoDisponible(Exception):
    pass


def configurado() -> bool:
    conf = ajustes()
    return bool(conf.paypal_client_id and conf.paypal_client_secret)


def _pedir(ruta: str, cabeceras: dict[str, str], datos: bytes | None = None) -> Any:
    peticion = urllib.request.Request(f"{ajustes().paypal_api_url}{ruta}", data=datos, headers=cabeceras)
    with urllib.request.urlopen(peticion, timeout=15) as respuesta:
        return json.load(respuesta)


def _token() -> str:
    conf = ajustes()
    secreto = conf.paypal_client_secret.get_secret_value() if conf.paypal_client_secret else ""
    credenciales = f"{conf.paypal_client_id}:{secreto}"
    respuesta = _pedir(
        "/v1/oauth2/token",
        {"Authorization": f"Basic {base64.b64encode(credenciales.encode()).decode()}"},
        b"grant_type=client_credentials",
    )
    return str(respuesta["access_token"])


def verificar_orden(id_orden: str, total: Decimal) -> bool:
    """True si la orden existe y lo cobrado coincide con el total del pedido."""
    try:
        token = _token()
    except (OSError, ValueError, KeyError) as error:
        raise PayPalNoDisponible from error
    try:
        orden = _pedir(f"/v2/checkout/orders/{id_orden}", {"Authorization": f"Bearer {token}"})
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return False
        raise PayPalNoDisponible from error
    except (OSError, ValueError) as error:
        raise PayPalNoDisponible from error

    cobrado = sum(
        (
            Decimal(cobro["amount"]["value"])
            for unidad in orden.get("purchase_units", [])
            for cobro in unidad.get("payments", {}).get("captures", [])
            if cobro.get("status") == "COMPLETED" and cobro.get("amount", {}).get("currency_code") == MONEDA
        ),
        Decimal("0"),
    )
    return orden.get("status") == "COMPLETED" and cobrado == total
