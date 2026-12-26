"""Un servidor local que habla el protocolo de órdenes de PayPal. Ninguna prueba sale a internet."""

import json
import threading
import time
from email.message import Message
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Self

import pytest

from app.nucleo.ajustes import ajustes
from app.pagos.servicio import pasarela


class PayPalFalso:
    def __init__(self) -> None:
        self.ordenes: dict[str, dict[str, Any]] = {}
        self.peticiones: list[str] = []
        self._creadas = 0
        self.capturas_hechas = 0
        self.rechazar = False
        self.motivo = "INSTRUMENT_DECLINED"
        self.caido = False
        self.cortar_tras_cobrar = False
        self.estado_de_captura = "COMPLETED"
        self.cobrar_de_menos = False
        self.tarda = 0.0
        self.cobra_tarde = False
        self.captura_sin_importe = False
        self.motivo_de_repetida = "ORDER_ALREADY_CAPTURED"
        self.tokens = 0
        self.token_valido = ""
        self.claves: set[str] = set()
        self._rechazadas: set[str] = set()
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

    def responder(
        self, metodo: str, ruta: str, cuerpo: bytes, cabeceras: Message
    ) -> tuple[int, dict[str, Any]]:
        self.peticiones.append(f"{metodo} {ruta}")
        if self.caido:
            time.sleep(self.tarda)
            return 503, {"name": "SERVICE_UNAVAILABLE"}
        if ruta == "/v1/oauth2/token":
            self.tokens += 1
            self.token_valido = f"token-{self.tokens}"
            return 200, {"access_token": self.token_valido, "expires_in": 32400}
        if cabeceras["Authorization"] != f"Bearer {self.token_valido}":
            return 401, {"error": "invalid_token"}
        clave = cabeceras.get("PayPal-Request-Id", "")
        if clave in self._rechazadas:
            return 422, {"details": [{"issue": self.motivo}]}
        self.claves |= {clave} - {""}
        partes = ruta.split("/")
        if ruta == "/v2/checkout/orders":
            return self._crear(json.loads(cuerpo))
        orden = self.ordenes.get(partes[4])
        if orden is None:
            return 404, {"name": "RESOURCE_NOT_FOUND", "details": [{"issue": "INVALID_RESOURCE_ID"}]}
        return self._capturar(orden, clave) if partes[-1] == "capture" else (200, orden)

    def _crear(self, cuerpo: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        self._creadas += 1
        orden = {"id": f"ORDEN{self._creadas}", "status": "CREATED", **cuerpo}
        self.ordenes[orden["id"]] = orden
        return 201, orden

    def cobrar(self, orden: dict[str, Any]) -> None:
        """Lo que hace PayPal por su cuenta con una captura que ya había recibido."""
        self.cobra_tarde = False
        self._capturar(orden, "")

    def dejar_captura_en(self, estado: str) -> None:
        for orden in self.ordenes.values():
            orden["purchase_units"][0]["payments"]["captures"][0]["status"] = estado

    def _capturar(self, orden: dict[str, Any], clave: str) -> tuple[int, dict[str, Any]]:
        time.sleep(self.tarda)
        if self.cobra_tarde:
            return 504, {}
        with self._turno:
            unidad = orden["purchase_units"][0]
            if "payments" in unidad:
                return 422, {"details": [{"issue": self.motivo_de_repetida}]}
            if self.rechazar:
                self._rechazadas.add(clave)
                return 422, {"details": [{"issue": self.motivo}]}
            self.capturas_hechas += 1
            importe = dict(unidad["amount"], value="0.01") if self.cobrar_de_menos else unidad["amount"]
            captura = {"id": f"CAP-{orden['id']}", "status": self.estado_de_captura, "amount": importe}
            if self.captura_sin_importe:
                del captura["amount"]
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
                estado, datos = falso.responder(self.command, self.path, cuerpo, self.headers)
                salida = json.dumps(datos).encode()
                self.send_response(estado)
                self.send_header("Content-Length", str(len(salida)))
                self.end_headers()
                self.wfile.write(salida)

            do_GET = do_POST = _atender  # noqa: N815

            def log_message(self, *_: object) -> None:
                pass

        return Manejador
