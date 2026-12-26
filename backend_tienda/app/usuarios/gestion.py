"""Qué puede cambiar la administración en las cuentas de otros."""

from sqlalchemy.orm import Session

from ..nucleo.errores import SinPermiso
from . import claves, consultas
from .esquemas import UsuarioUpdate
from .identidad import Identidad
from .modelos import ADMINISTRACION, Rol, Usuario


def _exigir_puede_editar(quien: Identidad, usuario: Usuario, cambios: UsuarioUpdate) -> None:
    es_propia = usuario.id_usuario == quien.id_usuario
    if quien.es_super_admin:
        if es_propia and cambios.rol not in (None, Rol.super_admin):
            raise SinPermiso(
                "No puedes cambiar tu propio rol. Los super administradores deben mantener su rol."
            )
        return

    if cambios.email_verificado is not None:
        raise SinPermiso("Solo los super administradores pueden modificar el estado de verificación de email")
    if cambios.rol not in (None, usuario.rol):
        raise SinPermiso("Solo los super administradores pueden asignar roles")
    if usuario.rol in ADMINISTRACION and not es_propia:
        raise SinPermiso(
            "No puedes modificar a otro administrador o super administrador. "
            "Solo puedes modificar tu propia cuenta o usuarios con rol 'cliente'"
        )


def actualizar(db: Session, id_usuario: int, cambios: UsuarioUpdate, quien: Identidad) -> Usuario:
    usuario = consultas.obtener(db, id_usuario)
    _exigir_puede_editar(quien, usuario, cambios)

    if cambios.correo is not None:
        usuario.correo = cambios.correo
    if cambios.contraseña is not None:
        usuario.contraseña = claves.cifrar(cambios.contraseña)
    if cambios.rol is not None:
        usuario.rol = cambios.rol
    if cambios.email_verificado is not None:
        usuario.email_verificado = cambios.email_verificado
        if usuario.verificado:
            usuario.token_confirmacion = None
            usuario.token_confirmacion_expira = None
    db.commit()
    return usuario


def exigir_puede_borrar(quien: Identidad, usuario: Usuario) -> None:
    if usuario.id_usuario == quien.id_usuario:
        raise SinPermiso("No puedes eliminarte a ti mismo")
    if usuario.rol in ADMINISTRACION and not quien.es_super_admin:
        raise SinPermiso(
            "No puedes eliminar a otro administrador o super administrador. "
            "Solo puedes eliminar usuarios con rol 'cliente'"
        )
