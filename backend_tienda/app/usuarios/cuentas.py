"""Alta, acceso y contraseña de una cuenta."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..nucleo.base_datos import de_uno_en_uno
from ..nucleo.errores import ErrorDeNegocio, SinIdentificar, SinPermiso
from ..nucleo.reloj import ahora
from . import claves, consultas, correos, intentos, pines
from .identidad import Identidad
from .modelos import ADMINISTRACION, Rol, Usuario

SIN_CONFIRMAR = "Aún no has confirmado tu correo. Pide un código para terminar de crear la cuenta."
PIN_NO_VALIDO = "El código no es correcto o ha caducado. Pide otro."


def crear(db: Session, correo: str) -> Usuario:
    """Nace sin contraseña ni permisos: la elige quien reciba el PIN."""
    usuario = Usuario(correo=correo, rol=Rol.cliente, fecha_creacion=ahora(), verificado=False)
    db.add(usuario)
    db.flush()
    return usuario


def crear_o_ascender(db: Session, correo: str, contraseña: str, rol: Rol) -> Usuario:
    usuario = consultas.por_correo(db, correo) or crear(db, correo)
    _poner_contraseña(usuario, contraseña)
    usuario.rol, usuario.verificado = rol, True
    db.commit()
    return usuario


def entrar(db: Session, correo: str, contraseña: str, ip: str) -> Usuario:
    clave = f"entrar:{intentos.red(ip)}:{correo.lower()}"
    intentos.contar(db, f"entrar:{intentos.red(ip)}", 50, intentos.CUARTO_DE_HORA)
    intentos.contar(db, clave, 5, intentos.CUARTO_DE_HORA)

    usuario = consultas.por_correo(db, correo)
    if not claves.coincide(contraseña, usuario.contraseña if usuario else None) or usuario is None:
        raise SinIdentificar("El correo o la contraseña no son correctos")
    if not usuario.verificado:
        raise SinPermiso(SIN_CONFIRMAR, sin_confirmar=True)
    intentos.olvidar(db, clave)
    return usuario


def limitar_envios(db: Session, correo: str, ip: str) -> None:
    red = intentos.red(ip)
    intentos.contar(db, f"pin:{red}", 20, intentos.HORA)
    intentos.contar(db, f"pin:{red}:{correo.lower()}", 5, intentos.HORA)
    intentos.olvidar(db, f"probar-pin:{red}:{correo.lower()}")


def enviar_pin(db: Session, correo: str) -> None:
    """Sin cuenta no envía nada, y no se lo cuenta a nadie."""
    usuario = consultas.por_correo(db, correo)
    if usuario is None:
        return
    pin = pines.renovar(db, usuario.id_usuario)
    db.commit()
    correos.enviar_pin(usuario.correo, pin, cuenta_nueva=not usuario.verificado)


def entrar_con_pin(db: Session, correo: str, pin: str, contraseña: str, ip: str) -> Usuario:
    """Estrena la cuenta o la recupera: fija la contraseña y cierra las sesiones que hubiera."""
    red = intentos.red(ip)
    intentos.contar(db, f"probar-pin:{red}", 30, intentos.HORA)
    intentos.contar(db, f"probar-pin:{red}:{correo.lower()}", 5, intentos.CUARTO_DE_HORA)
    usuario = consultas.por_correo(db, correo)
    if usuario is None or not pines.gastar(db, usuario.id_usuario, pin):
        raise ErrorDeNegocio(PIN_NO_VALIDO)
    _poner_contraseña(usuario, contraseña)
    usuario.verificado = True
    db.commit()
    return usuario


def cambiar_contraseña(db: Session, quien: Identidad, actual: str, nueva: str) -> Usuario:
    intentos.contar(db, f"contraseña:{quien.id_usuario}", 10, intentos.HORA)
    usuario = consultas.obtener(db, quien.id_usuario)
    if not claves.coincide(actual, usuario.contraseña):
        raise ErrorDeNegocio("La contraseña actual no es correcta")
    _poner_contraseña(usuario, nueva)
    db.commit()
    return usuario


def _poner_contraseña(usuario: Usuario, contraseña: str) -> None:
    usuario.contraseña = claves.cifrar(contraseña)
    usuario.sesiones_desde = ahora()


def _exigir_super_admin(db: Session, quien: Identidad, mensaje: str) -> None:
    """De uno en uno: si dos se quitan el rol a la vez, la tienda se queda sin ninguno."""
    de_uno_en_uno(db, "super_admin")
    if db.scalar(select(Usuario.rol).where(Usuario.id_usuario == quien.id_usuario)) != Rol.super_admin:
        raise SinPermiso(mensaje)


def cambiar_rol(db: Session, id_usuario: int, rol: Rol, quien: Identidad) -> Usuario:
    _exigir_super_admin(db, quien, "Solo un super administrador puede cambiar roles")
    if id_usuario == quien.id_usuario:
        raise SinPermiso("No puedes cambiar tu propio rol")
    usuario = consultas.obtener(db, id_usuario)
    usuario.rol = rol
    db.commit()
    return usuario


def borrar(db: Session, id_usuario: int, quien: Identidad) -> None:
    """Sus pedidos se conservan: llevan copia del contacto y del precio."""
    if id_usuario == quien.id_usuario:
        raise SinPermiso("No puedes eliminar tu propia cuenta")
    usuario = consultas.obtener(db, id_usuario)
    if usuario.rol in ADMINISTRACION:
        _exigir_super_admin(db, quien, "Solo un super administrador puede eliminar a otro administrador")
    db.delete(usuario)
    db.commit()
