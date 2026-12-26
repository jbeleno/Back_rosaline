from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, contains_eager

from ..nucleo.errores import NoEncontrado
from ..nucleo.paginacion import Paginacion
from ..usuarios.modelos import Usuario
from .modelos import Cliente


def obtener(db: Session, id_cliente: int) -> Cliente:
    cliente = db.get(Cliente, id_cliente)
    if cliente is None:
        raise NoEncontrado("Ese cliente no existe")
    return cliente


def de_usuario(db: Session, id_usuario: int) -> Cliente | None:
    return db.scalar(select(Cliente).where(Cliente.id_usuario == id_usuario))


def id_de_usuario(db: Session, id_usuario: int) -> int | None:
    return db.scalar(select(Cliente.id_cliente).where(Cliente.id_usuario == id_usuario))


def listar(db: Session, pagina: Paginacion, buscar: str | None) -> dict[str, Any]:
    consulta = (
        select(Cliente)
        .join(Cliente.usuario)
        .options(contains_eager(Cliente.usuario))
        .order_by(Cliente.id_cliente.desc())
    )
    if buscar and (texto := buscar.strip()):
        consulta = consulta.where(
            or_(
                func.concat_ws(" ", Cliente.nombre, Cliente.apellido).icontains(texto, autoescape=True),
                Usuario.correo.icontains(texto, autoescape=True),
                Cliente.telefono.contains(texto, autoescape=True),
            )
        )
    return pagina.listar(db, consulta)
