"""Quién hace la petición y qué puede tocar."""

from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer

from ..nucleo.base_datos import Sesion
from ..nucleo.errores import SinPermiso
from . import tokens
from .modelos import ADMINISTRACION, Rol, Usuario

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")


@dataclass(frozen=True, slots=True)
class Identidad:
    id_usuario: int
    correo: str
    rol: str
    expira: int

    @property
    def es_admin(self) -> bool:
        return self.rol in ADMINISTRACION

    @property
    def es_super_admin(self) -> bool:
        return self.rol == Rol.super_admin

    def exigir_propiedad(self, id_usuario: int, detalle: str) -> None:
        """La administración toca lo de todos; un cliente, solo lo suyo."""
        if not self.es_admin and id_usuario != self.id_usuario:
            raise SinPermiso(detalle)


def usuario_actual(db: Sesion, token: Annotated[str, Depends(oauth2_scheme)]) -> Identidad:
    datos = tokens.leer(token)
    # El rol sale de la base: un token emitido antes de un cambio de rol no lo conserva
    usuario = db.get(Usuario, datos.get("id_usuario")) if datos else None
    if datos is None or usuario is None:
        raise HTTPException(401, "Invalid or expired token", {"WWW-Authenticate": "Bearer"})
    return Identidad(usuario.id_usuario, datos["sub"], usuario.rol, datos["exp"])


Quien = Annotated[Identidad, Depends(usuario_actual)]


def solo_administracion(quien: Quien) -> Identidad:
    if not quien.es_admin:
        roles = [rol.value for rol in ADMINISTRACION]
        raise SinPermiso(f"Acceso denegado. Se requiere uno de los roles: {roles}")
    return quien


Admin = Annotated[Identidad, Depends(solo_administracion)]
