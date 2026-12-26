"""Alta, confirmación, acceso y contraseña de una cuenta."""

from sqlalchemy.orm import Session

from ..nucleo.errores import ErrorDeNegocio, NoEncontrado
from ..nucleo.reloj import ahora
from . import claves, consultas, intentos, pines
from .modelos import Rol, Usuario

PIN_NO_VALIDO = "PIN inválido o expirado. Solicita un nuevo PIN."


def crear(db: Session, correo: str, contraseña: str, rol: Rol = Rol.cliente) -> tuple[Usuario, str]:
    """Crea la cuenta sin confirmar y devuelve también su PIN de confirmación."""
    pin = pines.generar()
    usuario = Usuario(
        correo=correo,
        contraseña=claves.cifrar(contraseña),
        rol=rol,
        fecha_creacion=ahora(),
        email_verificado="N",
        token_confirmacion=pin,
        token_confirmacion_expira=pines.caducidad(),
    )
    db.add(usuario)
    db.commit()
    return usuario, pin


def registrar(db: Session, correo: str, contraseña: str) -> tuple[Usuario, str]:
    if consultas.por_correo(db, correo):
        raise ErrorDeNegocio("Correo ya registrado")
    return crear(db, correo, contraseña)


def entrar(db: Session, correo: str, contraseña: str) -> Usuario | None:
    """La cuenta si la contraseña es la suya, esté o no confirmada."""
    usuario = consultas.por_correo(db, correo)
    if usuario is None:
        return None
    intentos.reservar_login(db, usuario)
    if not claves.coincide(contraseña, usuario.contraseña):
        return None
    intentos.limpiar_login(db, usuario)
    return usuario


def confirmar(db: Session, correo: str, pin: str) -> None:
    usuario = consultas.por_correo(db, correo)
    if usuario is None:
        raise NoEncontrado("Usuario no encontrado")
    if usuario.verificado:
        raise ErrorDeNegocio("La cuenta ya está confirmada")
    if not intentos.comprobar_pin(db, usuario, "confirmacion", pin):
        raise ErrorDeNegocio("PIN de confirmación inválido")
    if usuario.token_confirmacion_expira and ahora() > usuario.token_confirmacion_expira:
        raise ErrorDeNegocio("El PIN de confirmación ha expirado. Solicita un nuevo PIN.")

    usuario.email_verificado = "S"
    usuario.token_confirmacion = None
    usuario.token_confirmacion_expira = None
    db.commit()


def renovar_confirmacion(db: Session, correo: str) -> tuple[Usuario, str]:
    usuario = consultas.por_correo(db, correo)
    if usuario is None:
        raise NoEncontrado("Si el correo existe y no está confirmado, se enviará un nuevo PIN")
    if usuario.verificado:
        raise ErrorDeNegocio("La cuenta ya está confirmada")

    pin = pines.generar()
    usuario.token_confirmacion = pin
    usuario.intentos_confirmacion = 0
    usuario.token_confirmacion_expira = pines.caducidad()
    db.commit()
    return usuario, pin


def pedir_recuperacion(db: Session, correo: str) -> tuple[Usuario, str] | None:
    usuario = consultas.por_correo(db, correo)
    if usuario is None:
        return None
    pin = pines.generar()
    usuario.token_reset = pin
    usuario.intentos_reset = 0
    usuario.token_reset_expira = pines.caducidad()
    db.commit()
    return usuario, pin


def cuenta_del_pin(db: Session, correo: str, pin: str) -> Usuario | None:
    """La cuenta que pidió recuperar la contraseña con ese PIN, o None si el PIN no vale."""
    usuario = consultas.por_correo(db, correo)
    if usuario is None or not usuario.token_reset_expira or ahora() > usuario.token_reset_expira:
        return None
    return usuario if intentos.comprobar_pin(db, usuario, "reset", pin) else None


def cambiar_con_pin(db: Session, correo: str, pin: str, nueva: str) -> None:
    usuario = cuenta_del_pin(db, correo, pin)
    if usuario is None:
        raise ErrorDeNegocio(PIN_NO_VALIDO)
    usuario.contraseña = claves.cifrar(nueva)
    usuario.token_reset = None
    usuario.token_reset_expira = None
    intentos.limpiar_login(db, usuario)


def cambiar_contraseña(db: Session, id_usuario: int, actual: str, nueva: str) -> None:
    usuario = consultas.obtener(db, id_usuario)
    if not claves.coincide(actual, usuario.contraseña):
        raise ErrorDeNegocio("Contraseña actual incorrecta")
    usuario.contraseña = claves.cifrar(nueva)
    db.commit()
