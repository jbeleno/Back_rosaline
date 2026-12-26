"""Cliente de la API de órdenes de PayPal (v2)."""

import base64
import http.client
import json
import threading
import time
import urllib.error
import urllib.request
from decimal import Decimal, InvalidOperation
from typing import Any

from ..nucleo.ajustes import ajustes
from . import monedas
from .pasarela import Cobro, CobroRechazado, PasarelaNoDisponible, Situacion

SEGUNDOS = 10
RECHAZOS = {"INSTRUMENT_DECLINED", "PAYER_ACTION_REQUIRED", "ORDER_NOT_APPROVED", "PAYER_CANNOT_PAY"}
SIN_COBRO = {"DECLINED", "FAILED", "REFUNDED"}
SIN_AUTORIZAR = 401
NO_EXISTE = 404
NO_PROCEDE = 422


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
    except (OSError, ValueError, http.client.HTTPException) as error:
        raise PasarelaNoDisponible(repr(error)) from error


def _motivos(error: urllib.error.HTTPError) -> set[str]:
    try:
        return {detalle["issue"] for detalle in json.load(error).get("details", [])}
    except (OSError, ValueError, KeyError, AttributeError, TypeError):
        return set()


class PayPal:
    def __init__(self) -> None:
        self._token = ""
        self._caduca = 0.0
        self._fallo = 0.0
        self._turno = threading.Lock()

    def crear_orden(self, referencia: str, monto: Decimal, moneda: str, clave: str) -> str:
        try:
            importe = {"currency_code": moneda, "value": monedas.importe(monto, moneda)}
            unidad = {
                "reference_id": referencia,
                "description": f"Pedido {referencia} de Rosaline Bakery",
                "amount": importe,
            }
            cuerpo = {"intent": "CAPTURE", "purchase_units": [unidad]}
            return str(self._autorizada("/v2/checkout/orders", cuerpo, clave)["id"])
        except (ErrorDePayPal, KeyError, ValueError) as error:
            raise PasarelaNoDisponible(str(error)) from error

    def capturar(self, orden: str, clave: str) -> Cobro:
        try:
            return _leer(self._autorizada(f"/v2/checkout/orders/{orden}/capture", {}, clave))
        except ErrorDePayPal as error:
            if "ORDER_ALREADY_CAPTURED" in error.motivos:
                return self.consultar(orden)
            if error.motivos & RECHAZOS:
                raise CobroRechazado(str(error)) from error
            if error.estado in (NO_PROCEDE, NO_EXISTE):
                return self._confirmar_negativa(orden, error)
            raise PasarelaNoDisponible(str(error)) from error

    def _confirmar_negativa(self, orden: str, error: ErrorDePayPal) -> Cobro:
        """Un no por un motivo cualquiera: si la orden sigue sin cobrar, no se cobrará, y hace falta otra."""
        cobro = self.consultar(orden)
        if cobro.situacion == Situacion.sin_cobrar:
            raise CobroRechazado(str(error), orden_cerrada=True) from error
        return cobro

    def consultar(self, orden: str) -> Cobro:
        try:
            return _leer(self._autorizada(f"/v2/checkout/orders/{orden}"))
        except ErrorDePayPal as error:
            if error.estado == NO_EXISTE:
                return Cobro(Situacion.no_existe)
            raise PasarelaNoDisponible(str(error)) from error

    def _autorizada(self, ruta: str, cuerpo: dict[str, Any] | None = None, clave: str = "") -> Any:
        datos = None if cuerpo is None else json.dumps(cuerpo).encode()
        cabeceras = {"Content-Type": "application/json"} | ({"PayPal-Request-Id": clave} if clave else {})
        token = self._vigente()
        try:
            return _pedir(ruta, cabeceras | {"Authorization": f"Bearer {token}"}, datos)
        except ErrorDePayPal as error:
            if error.estado != SIN_AUTORIZAR:
                raise
            self._descartar(token)
        return _pedir(ruta, cabeceras | {"Authorization": f"Bearer {self._vigente()}"}, datos)

    def _vigente(self) -> str:
        llegada = time.monotonic()
        with self._turno:
            if time.monotonic() >= self._caduca:
                # Si falló mientras se hacía cola, no hace falta que cada uno espere lo mismo
                if self._fallo > llegada:
                    raise PasarelaNoDisponible("PayPal no ha dejado identificarse")
                self._renovar()
            return self._token

    def _descartar(self, token: str) -> None:
        """PayPal puede revocarlo antes de tiempo. Si otro hilo ya lo cambió, vale el nuevo."""
        with self._turno:
            if self._token == token:
                self._caduca = 0.0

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
        except (PasarelaNoDisponible, ErrorDePayPal, KeyError) as error:
            self._fallo = time.monotonic()
            raise PasarelaNoDisponible(str(error)) from error


def _leer(orden: Any) -> Cobro:
    try:
        return _cobro_de(orden)
    except (KeyError, TypeError, AttributeError, InvalidOperation) as error:
        raise PasarelaNoDisponible(f"PayPal respondió algo que no se entiende: {error!r}") from error


def _cobro_de(orden: Any) -> Cobro:
    """Una orden nuestra tiene una sola unidad y, si se cobra, una sola captura que valga."""
    capturas = [
        captura
        for unidad in orden.get("purchase_units", [])
        for captura in unidad.get("payments", {}).get("captures", [])
    ]
    for captura in capturas:
        if captura["status"] in SIN_COBRO:
            continue
        # Lo que no es un cobro limpio, como una devolución parcial, lo mira la tienda
        cobrada = captura["status"] == "COMPLETED"
        return Cobro(
            Situacion.cobrado if cobrada else Situacion.retenido,
            str(captura["id"]),
            Decimal(captura["amount"]["value"]),
            str(captura["amount"]["currency_code"]),
        )
    if capturas:
        raise CobroRechazado(f"PayPal dejó la captura en {capturas[-1]['status']}", orden_cerrada=True)
    return Cobro(Situacion.sin_cobrar)
