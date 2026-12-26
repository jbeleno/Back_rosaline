from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..nucleo.base_datos import de_uno_en_uno
from ..nucleo.errores import ErrorDeNegocio, NoEncontrado
from ..nucleo.reloj import ahora
from ..usuarios import consultas as usuarios
from ..usuarios import cuentas
from . import consultas
from .esquemas import DatosCliente, DatosDireccion, Registro
from .modelos import Cliente, Direccion

MAX_DIRECCIONES = 10


def registrar(db: Session, datos: Registro) -> None:
    """
    Crea la cuenta sin contraseña y le envía el PIN con el que se estrena.

    Si el correo ya tiene una confirmada, no toca sus datos: solo le envía el PIN para entrar.
    """
    de_uno_en_uno(db, f"registro {datos.correo.lower()}")
    usuario = usuarios.por_correo(db, datos.correo)
    if usuario is None:
        usuario = cuentas.crear(db, datos.correo)
    if not usuario.verificado:
        guardar_perfil(db, usuario.id_usuario, datos)
    db.commit()
    cuentas.enviar_pin(db, datos.correo)


def guardar_perfil(db: Session, id_usuario: int, datos: DatosCliente) -> Cliente:
    de_uno_en_uno(db, f"perfil {id_usuario}")
    cliente = consultas.de_usuario(db, id_usuario)
    if cliente is None:
        cliente = Cliente(id_usuario=id_usuario, fecha_registro=ahora())
        db.add(cliente)
    cliente.nombre, cliente.apellido, cliente.telefono = datos.nombre, datos.apellido, datos.telefono
    db.commit()
    return cliente


def _del_perfil(cliente: Cliente, id_direccion: int) -> Direccion:
    for direccion in cliente.direcciones:
        if direccion.id_direccion == id_direccion:
            return direccion
    raise NoEncontrado("Esa dirección no está en tu cuenta")


def perfil(db: Session, id_usuario: int) -> Cliente:
    """Para cambiar sus direcciones: de una en una, porque solo una puede ser la principal."""
    cliente = db.scalar(select(Cliente).where(Cliente.id_usuario == id_usuario).with_for_update())
    if cliente is None:
        raise ErrorDeNegocio("Completa primero tu nombre")
    return cliente


def _dejar_principal(db: Session, cliente: Cliente) -> None:
    """Solo una puede serlo, y lo comprueba un índice: primero se quita la que hubiera."""
    db.execute(update(Direccion).where(Direccion.id_cliente == cliente.id_cliente).values(principal=False))


def guardar_direccion(
    db: Session, cliente: Cliente, datos: DatosDireccion, id_direccion: int | None = None
) -> Cliente:
    if id_direccion is None:
        if len(cliente.direcciones) >= MAX_DIRECCIONES:
            raise ErrorDeNegocio(f"Puedes guardar hasta {MAX_DIRECCIONES} direcciones")
        direccion = Direccion(id_cliente=cliente.id_cliente, principal=False)
    else:
        direccion = _del_perfil(cliente, id_direccion)
    principal = datos.principal or direccion.principal or not cliente.direcciones
    if principal:
        _dejar_principal(db, cliente)
    direccion.direccion, direccion.indicaciones = datos.direccion, datos.indicaciones
    direccion.principal = principal
    db.add(direccion)
    db.commit()
    db.refresh(cliente)
    return cliente


def borrar_direccion(db: Session, cliente: Cliente, id_direccion: int) -> Cliente:
    direccion = _del_perfil(cliente, id_direccion)
    quedan = [otra for otra in cliente.direcciones if otra is not direccion]
    era_principal = direccion.principal
    db.delete(direccion)
    db.flush()
    if era_principal and quedan:
        quedan[0].principal = True
    db.commit()
    db.refresh(cliente)
    return cliente
