"""Registro y perfil de quien compra."""

from typing import Any

from fastapi import APIRouter, BackgroundTasks, status

from ..nucleo import autoria
from ..nucleo.base_datos import Sesion, SessionLocal
from ..nucleo.tipos import Id
from ..usuarios import cuentas
from ..usuarios.esquemas import Mensaje
from ..usuarios.identidad import Identidad, Ip, Quien
from ..usuarios.modelos import Rol
from . import consultas, modelos, servicio
from .esquemas import Cliente, DatosCliente, DatosDireccion, Perfil, Registro

rutas = APIRouter(tags=["Perfil"])

REVISA_TU_CORREO = "Te hemos enviado un código a tu correo. Escríbelo para terminar. Caduca en 15 minutos."


def _registrar(datos: Registro, origen: dict[str, Any]) -> None:
    with SessionLocal(info=origen) as db:
        servicio.registrar(db, datos)


@rutas.post("/registro", status_code=status.HTTP_202_ACCEPTED, summary="Crear una cuenta")
def registrar(datos: Registro, ip: Ip, db: Sesion, despues: BackgroundTasks) -> Mensaje:
    """
    Envía un código al correo; la cuenta se estrena en `/usuarios/pin/entrar`, eligiendo contraseña.

    Responde lo mismo si el correo ya tenía cuenta.
    """
    cuentas.limitar_envios(db, datos.correo, ip)
    despues.add_task(_registrar, datos, autoria.origen(db))
    return Mensaje(mensaje=REVISA_TU_CORREO)


def _perfil(quien: Identidad, cliente: modelos.Cliente | None) -> Perfil:
    return Perfil(
        id_usuario=quien.id_usuario,
        correo=quien.correo,
        rol=Rol(quien.rol),
        cliente=Cliente.model_validate(cliente) if cliente else None,
    )


@rutas.get("/perfil", summary="Mi cuenta")
def leer(quien: Quien, db: Sesion) -> Perfil:
    return _perfil(quien, consultas.de_usuario(db, quien.id_usuario))


@rutas.put("/perfil", summary="Cambiar mi nombre o mi teléfono")
def guardar(datos: DatosCliente, quien: Quien, db: Sesion) -> Perfil:
    return _perfil(quien, servicio.guardar_perfil(db, quien.id_usuario, datos))


@rutas.post("/perfil/direcciones", status_code=status.HTTP_201_CREATED, summary="Guardar una dirección")
def crear_direccion(datos: DatosDireccion, quien: Quien, db: Sesion) -> Perfil:
    cliente = servicio.perfil(db, quien.id_usuario)
    return _perfil(quien, servicio.guardar_direccion(db, cliente, datos))


@rutas.put("/perfil/direcciones/{id_direccion}", summary="Cambiar una dirección")
def cambiar_direccion(id_direccion: Id, datos: DatosDireccion, quien: Quien, db: Sesion) -> Perfil:
    cliente = servicio.perfil(db, quien.id_usuario)
    return _perfil(quien, servicio.guardar_direccion(db, cliente, datos, id_direccion))


@rutas.delete("/perfil/direcciones/{id_direccion}", summary="Borrar una dirección")
def borrar_direccion(id_direccion: Id, quien: Quien, db: Sesion) -> Perfil:
    cliente = servicio.perfil(db, quien.id_usuario)
    return _perfil(quien, servicio.borrar_direccion(db, cliente, id_direccion))
