"""Entrar, recuperar la cuenta y cambiar la contraseña."""

from fastapi import APIRouter, BackgroundTasks, status

from ..nucleo.base_datos import Sesion, SessionLocal
from . import cuentas, tokens
from .esquemas import Acceso, CambiarContraseña, Entrar, EntrarConPin, Mensaje, PedirPin
from .identidad import Ip, Quien
from .modelos import Rol, Usuario

rutas = APIRouter(tags=["Sesión"])

PIN_ENVIADO = "Si ese correo tiene cuenta, le hemos enviado un código. Caduca en 15 minutos."


def _acceso(usuario: Usuario) -> Acceso:
    return Acceso(access_token=tokens.emitir(usuario.id_usuario), correo=usuario.correo, rol=Rol(usuario.rol))


@rutas.post("/login", summary="Entrar con correo y contraseña")
def entrar(datos: Entrar, ip: Ip, db: Sesion) -> Acceso:
    return _acceso(cuentas.entrar(db, datos.correo, datos.contraseña, ip))


def _enviar_pin(correo: str) -> None:
    with SessionLocal() as db:
        cuentas.enviar_pin(db, correo)


@rutas.post("/usuarios/pin", status_code=status.HTTP_202_ACCEPTED, summary="Pedir un código por correo")
def pedir_pin(datos: PedirPin, ip: Ip, db: Sesion, despues: BackgroundTasks) -> Mensaje:
    """Responde lo mismo, y tarda lo mismo, exista o no la cuenta."""
    cuentas.limitar_envios(db, datos.correo, ip)
    despues.add_task(_enviar_pin, datos.correo)
    return Mensaje(mensaje=PIN_ENVIADO)


@rutas.post("/usuarios/pin/entrar", summary="Entrar con el código y elegir contraseña")
def entrar_con_pin(datos: EntrarConPin, ip: Ip, db: Sesion) -> Acceso:
    """Confirma una cuenta nueva o recupera una existente. Cierra las sesiones abiertas."""
    return _acceso(cuentas.entrar_con_pin(db, datos.correo, datos.pin, datos.contraseña, ip))


@rutas.put("/usuarios/yo/contraseña", summary="Cambiar mi contraseña")
def cambiar_contraseña(datos: CambiarContraseña, quien: Quien, db: Sesion) -> Acceso:
    """Cierra las demás sesiones y devuelve un token nuevo para esta."""
    return _acceso(cuentas.cambiar_contraseña(db, quien, datos.actual, datos.nueva))
