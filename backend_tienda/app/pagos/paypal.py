"""Cliente de la API de órdenes de PayPal (v2)."""

import base64
import json
import threading
import time
import urllib.error
import urllib.request
from decimal import Decimal
from typing import Any

from ..nucleo.ajustes import ajustes
from . import monedas
from .pasarela import Cobro, CobroRechazado, PasarelaNoDisponible, Situacion

SEGUNDOS = 10
RECHAZOS = {"INSTRUMENT_DECLINED", "PAYER_ACTION_REQUIRED", "ORDER_NOT_APPROVED", "PAYER_CANNOT_PAY"}
RETENIDOS = {"PENDING"}


class ErrorDePayPal(Exception):
    def __init__(self, estado: int, motivos: set[str]):
        super().__init__(f"PayPal respondió {estado}: {', '.join(sorted(motivos)) or 'sin motivo'}")
        self.estado = estado
        self.motivos = motivos


def _pedir(ruta: str, cabeceras: dict[str, str], datos: bytes | None = None) -> Any:
    peticion = urllib.request.Request(f"{ajustes().paypal_api_url}{ruta}", data=datos, headers=cabeceras)
    try:
        with urllib.request.urlopen(peticion, timeout=SEGUNDOS) as respuesta:
            return json.load(respuesta)
    except urllib.error.HTTPError as error:
        raise ErrorDePayPal(error.code, _motivos(error)) from error
    except (OSError, ValueError) as error:
        raise PasarelaNoDisponible(str(error)) from error


def _motivos(error: urllib.error.HTTPError) -> set[str]:
    try:
        return {detalle["issue"] for detalle in json.load(error).get("details", [])}
    except (OSError, ValueError, KeyError, AttributeError, TypeError):
        return set()


class PayPal:
    def __init__(self) -> None:
        self._token = ""
        self._caduca = 0.0
        self._turno = threading.Lock()

    def crear_orden(self, referencia: str, monto: Decimal, moneda: str) -> str:
        cuerpo = {
            "intent": "CAPTURE",
            "purchase_units": [
                {
                    "reference_id": referencia,
                    "description": f"Pedido {referencia} de Rosaline Bakery",
                    "amount": {"currency_code": moneda, "value": monedas.importe(monto, moneda)},
                }
            ],
        }
        try:
            return str(self._autorizada("/v2/checkout/orders", cuerpo, f"orden-{referencia}")["id"])
        except (ErrorDePayPal, KeyError) as error:
            raise PasarelaNoDisponible(str(error)) from error

    def capturar(self, orden: str) -> Cobro:
        try:
            return _leer(self._autorizada(f"/v2/checkout/orders/{orden}/capture", {}, f"captura-{orden}"))
        except ErrorDePayPal as error:
            if "ORDER_ALREADY_CAPTURED" in error.motivos:
                return self.consultar(orden)
            if error.motivos & RECHAZOS:
                raise CobroRechazado(str(error)) from error
            raise PasarelaNoDisponible(str(error)) from error

    def consultar(self, orden: str) -> Cobro:
        try:
            return _leer(self._autorizada(f"/v2/checkout/orders/{orden}"))
        except ErrorDePayPal as error:
            if error.estado == 404:
                return Cobro(Situacion.sin_cobrar)
            raise PasarelaNoDisponible(str(error)) from error

    def _autorizada(self, ruta: str, cuerpo: dict[str, Any] | None = None, clave: str = "") -> Any:
        cabeceras = {"Authorization": f"Bearer {self._vigente()}", "Content-Type": "application/json"}
        if clave:
            # Repetir la petición con la misma clave devuelve el resultado de la primera
            cabeceras["PayPal-Request-Id"] = clave
        return _pedir(ruta, cabeceras, None if cuerpo is None else json.dumps(cuerpo).encode())

    def _vigente(self) -> str:
        with self._turno:
            if time.monotonic() >= self._caduca:
                self._renovar()
            return self._token

    def _renovar(self) -> None:
        conf = ajustes()
        secreto = conf.paypal_client_secret.get_secret_value() if conf.paypal_client_secret else ""
        credenciales = base64.b64encode(f"{conf.paypal_client_id}:{secreto}".encode()).decode()
        try:
            datos = _pedir(
                "/v1/oauth2/token",
                {"Authorization": f"Basic {credenciales}"},
                b"grant_type=client_credentials",
            )
            self._token = str(datos["access_token"])
            self._caduca = time.monotonic() + int(datos.get("expires_in", 0)) - 60
        except (ErrorDePayPal, KeyError) as error:
            raise PasarelaNoDisponible(str(error)) from error


def _leer(orden: Any) -> Cobro:
    """Una orden nuestra tiene una sola unidad y, si se cobra, una sola captura que valga."""
    capturas = [
        captura
        for unidad in orden.get("purchase_units", [])
        for captura in unidad.get("payments", {}).get("captures", [])
    ]
    for captura in capturas:
        cobrada, retenida = captura.get("status") == "COMPLETED", captura.get("status") in RETENIDOS
        if cobrada or retenida:
            return Cobro(
                Situacion.cobrado if cobrada else Situacion.retenido,
                str(captura["id"]),
                Decimal(captura["amount"]["value"]),
                str(captura["amount"]["currency_code"]),
            )
    if capturas:
        raise CobroRechazado(f"PayPal dejó la captura en {capturas[-1].get('status')}")
    return Cobro(Situacion.sin_cobrar)
