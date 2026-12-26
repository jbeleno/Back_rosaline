"""
La base de las pruebas: la de `TEST_POSTGRES_URL` o un PostgreSQL propio que se levanta y se tira.

Lo segundo solo pide tener los binarios instalados; no toca ningún servidor que ya esté en marcha.
"""

import atexit
import os
import shutil
import socket
import subprocess
import tempfile
from pathlib import Path

SITIOS = (
    "/opt/homebrew/opt/postgresql@*/bin",
    "/usr/local/opt/postgresql@*/bin",
    "/usr/lib/postgresql/*/bin",
)


def _binarios() -> Path:
    if en_el_path := shutil.which("initdb"):
        return Path(en_el_path).parent
    for patron in SITIOS:
        if encontrados := sorted(Path("/").glob(f"{patron[1:]}/initdb")):
            return encontrados[-1].parent
    raise SystemExit(
        "Las pruebas necesitan PostgreSQL: instálalo o apunta TEST_POSTGRES_URL a una base vacía"
    )


def _puerto_libre() -> int:
    with socket.socket() as enchufe:
        enchufe.bind(("127.0.0.1", 0))
        return enchufe.getsockname()[1]


def _levantar() -> str:
    binarios, carpeta = _binarios(), Path(tempfile.mkdtemp(prefix="rosaline-pg-"))
    puerto, datos = _puerto_libre(), carpeta / "datos"
    entorno = os.environ | {"LC_ALL": "C"}

    def correr(programa: str, *argumentos: str) -> None:
        subprocess.run([binarios / programa, *argumentos], check=True, capture_output=True, env=entorno)

    correr("initdb", "-D", str(datos), "-U", "rosaline", "-A", "trust", "-E", "UTF8")
    opciones = f"-h 127.0.0.1 -p {puerto} -k {carpeta} -c fsync=off -c synchronous_commit=off"
    correr("pg_ctl", "-D", str(datos), "-w", "-l", str(carpeta / "log"), "-o", opciones, "start")

    def tirar() -> None:
        correr("pg_ctl", "-D", str(datos), "-m", "immediate", "stop")
        shutil.rmtree(carpeta, ignore_errors=True)

    atexit.register(tirar)
    return f"postgresql://rosaline@127.0.0.1:{puerto}/postgres"


def url() -> str:
    return os.environ.get("TEST_POSTGRES_URL") or _levantar()
