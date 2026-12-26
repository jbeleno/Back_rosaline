from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..nucleo.errores import NoEncontrado
from ..nucleo.paginacion import Paginacion
from ..usuarios.identidad import Identidad
from .modelos import Cliente


def obtener(db: Session, id_cliente: int) -> Cliente:
    cliente = db.get(Cliente, id_cliente)
    if cliente is None:
        raise NoEncontrado("Cliente no encontrado")
    return cliente


def de_usuario(db: Session, id_usuario: int) -> Cliente | None:
    return db.scalar(select(Cliente).where(Cliente.id_usuario == id_usuario))


def listar(db: Session, pagina: Paginacion) -> Sequence[Cliente]:
    return db.scalars(pagina.aplicar(select(Cliente).order_by(Cliente.id_cliente))).all()


def perfil_de(db: Session, quien: Identidad) -> Cliente:
    cliente = de_usuario(db, quien.id_usuario)
    if cliente is None:
        raise NoEncontrado("Cliente no encontrado")
    return cliente


def exigir_propio(db: Session, id_cliente: int, quien: Identidad, detalle: str) -> None:
    """Un cliente solo usa su propio perfil; la administración, cualquiera."""
    if not quien.es_admin:
        quien.exigir_propiedad(obtener(db, id_cliente).id_usuario, detalle)
