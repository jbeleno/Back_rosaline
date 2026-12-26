"""Quién hace la petición y qué puede tocar."""

from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from ..nucleo.base_datos import Sesion
from ..nucleo.errores import SinPermiso
from . import tokens
from .modelos import ADMINISTRACION, Rol, Usuario

portador = HTTPBearer(auto_error=False, description="El token que devuelve `/login`")
Credenciales = Annotated[HTTPAuthorizationCredentials | None, Depends(portador)]


@dataclass(frozen=True, slots=True)
class Identidad:
    id_usuario: int
    correo: str
    rol: str

    @property
    def es_admin(self) -> bool:
        return self.rol in ADMINISTRACION

    @property
    def es_super_admin(self) -> bool:
        return self.rol == Rol.super_admin


def quizas_alguien(db: Sesion, credenciales: Credenciales) -> Identidad | None:
    """Quien compra sin cuenta no manda token; uno que ya no vale es un 401, no un anónimo."""
    if credenciales is None:
        return None
    token = tokens.leer(credenciales.credentials)
    usuario = db.get(Usuario, token.id_usuario) if token else None
    caducada = token and usuario and usuario.sesiones_desde and token.emitido < usuario.sesiones_desde
    if usuario is None or caducada:
        raise HTTPException(401, "Tu sesión ha caducado. Vuelve a entrar.", {"WWW-Authenticate": "Bearer"})
    db.info["usuario_id"], db.info["usuario_email"] = usuario.id_usuario, usuario.correo
    # El rol sale de la base: quitarlo tiene efecto en la siguiente petición
    return Identidad(usuario.id_usuario, usuario.correo, usuario.rol)


QuizasQuien = Annotated[Identidad | None, Depends(quizas_alguien)]


def alguien(quien: QuizasQuien) -> Identidad:
    if quien is None:
        raise HTTPException(401, "Entra en tu cuenta para continuar", {"WWW-Authenticate": "Bearer"})
    return quien


Quien = Annotated[Identidad, Depends(alguien)]


def solo_administracion(quien: Quien) -> Identidad:
    if not quien.es_admin:
        raise SinPermiso("Esto solo lo puede hacer la administración de la tienda")
    return quien


Admin = Annotated[Identidad, Depends(solo_administracion)]


def _origen(peticion: Request) -> str:
    return peticion.client.host if peticion.client else ""


Ip = Annotated[str, Depends(_origen)]
