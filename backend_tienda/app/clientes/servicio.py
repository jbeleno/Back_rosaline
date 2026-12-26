from sqlalchemy.orm import Session

from ..nucleo.errores import ErrorDeNegocio, NoEncontrado
from ..nucleo.reloj import ahora
from ..usuarios.modelos import Usuario
from . import consultas
from .esquemas import ClienteCreate
from .modelos import Cliente


def _exigir_cuenta_sin_perfil(db: Session, id_usuario: int) -> None:
    if db.get(Usuario, id_usuario) is None:
        raise NoEncontrado(f"Usuario con ID {id_usuario} no encontrado")
    if consultas.de_usuario(db, id_usuario):
        raise ErrorDeNegocio(f"El usuario con ID {id_usuario} ya tiene un perfil de cliente")


def crear(db: Session, datos: ClienteCreate) -> Cliente:
    _exigir_cuenta_sin_perfil(db, datos.id_usuario)
    cliente = Cliente(**datos.model_dump(), fecha_registro=ahora())
    db.add(cliente)
    db.commit()
    return cliente


def actualizar(db: Session, cliente: Cliente, datos: ClienteCreate) -> Cliente:
    if datos.id_usuario != cliente.id_usuario:
        _exigir_cuenta_sin_perfil(db, datos.id_usuario)
    for campo, valor in datos.model_dump().items():
        setattr(cliente, campo, valor)
    db.commit()
    return cliente
