"""Un servidor local que habla el protocolo de órdenes de PayPal. Ninguna prueba sale a internet."""

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Self

import pytest

from app.nucleo.ajustes import ajustes
from app.pagos.servicio import pasarela


class PayPalFalso:
    def __init__(self) -> None:
        self.ordenes: dict[str, dict[str, Any]] = {}
        self.peticiones: list[str] = []
        self.capturas_hechas = 0
        self.rechazar = False
        self.caido = False
        self.cortar_tras_cobrar = False
        self.estado_de_captura = "COMPLETED"
        self.cobrar_de_menos = False
        self.tarda = 0.0
        self._turno = threading.Lock()
        self._servidor = ThreadingHTTPServer(("127.0.0.1", 0), self._manejador())

    def __enter__(self) -> Self:
        threading.Thread(target=self._servidor.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *_: object) -> None:
        self._servidor.shutdown()
        self._servidor.server_close()

    def configurar(self, monkeypatch: pytest.MonkeyPatch) -> None:
        from pydantic import SecretStr

        monkeypatch.setattr(ajustes(), "paypal_client_id", "cliente")
        monkeypatch.setattr(ajustes(), "paypal_client_secret", SecretStr("secreto"))
        monkeypatch.setattr(ajustes(), "paypal_api_url", f"http://127.0.0.1:{self._servidor.server_port}")
        pasarela.cache_clear()

    def responder(self, metodo: str, ruta: str, cuerpo: bytes) -> tuple[int, dict[str, Any]]:
        self.peticiones.append(f"{metodo} {ruta}")
        if self.caido:
            return 503, {"name": "SERVICE_UNAVAILABLE"}
        if ruta == "/v1/oauth2/token":
            return 200, {"access_token": "token", "expires_in": 32400}
        partes = ruta.split("/")
        if ruta == "/v2/checkout/orders":
            return self._crear(json.loads(cuerpo))
        orden = self.ordenes.get(partes[4])
        if orden is None:
            return 404, {"name": "RESOURCE_NOT_FOUND", "details": [{"issue": "INVALID_RESOURCE_ID"}]}
        return self._capturar(orden) if partes[-1] == "capture" else (200, orden)

    def _crear(self, cuerpo: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        orden = {"id": f"ORDEN{len(self.ordenes) + 1}", "status": "CREATED", **cuerpo}
        self.ordenes[orden["id"]] = orden
        return 201, orden

    def _capturar(self, orden: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        time.sleep(self.tarda)
        with self._turno:
            unidad = orden["purchase_units"][0]
            if "payments" in unidad:
                return 422, {"details": [{"issue": "ORDER_ALREADY_CAPTURED"}]}
            if self.rechazar:
                return 422, {"details": [{"issue": "INSTRUMENT_DECLINED"}]}
            self.capturas_hechas += 1
            importe = dict(unidad["amount"], value="0.01") if self.cobrar_de_menos else unidad["amount"]
            captura = {"id": f"CAP-{orden['id']}", "status": self.estado_de_captura, "amount": importe}
            unidad["payments"] = {"captures": [captura]}
            orden["status"] = "COMPLETED"
        if self.cortar_tras_cobrar:
            self.cortar_tras_cobrar = False
            return 500, {}
        return 201, orden

    def _manejador(falso) -> type[BaseHTTPRequestHandler]:  # noqa: N805
        class Manejador(BaseHTTPRequestHandler):
            def _atender(self) -> None:
                cuerpo = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                estado, datos = falso.responder(self.command, self.path, cuerpo)
                salida = json.dumps(datos).encode()
                self.send_response(estado)
                self.send_header("Content-Length", str(len(salida)))
                self.end_headers()
                self.wfile.write(salida)

            do_GET = do_POST = _atender  # noqa: N815

            def log_message(self, *_: object) -> None:
                pass

        return Manejador
