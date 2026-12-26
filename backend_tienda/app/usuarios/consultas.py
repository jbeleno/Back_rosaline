from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..nucleo.errores import NoEncontrado
from ..nucleo.paginacion import Paginacion
from .modelos import Usuario


def por_correo(db: Session, correo: str) -> Usuario | None:
    return db.scalar(select(Usuario).where(Usuario.correo == correo))


def obtener(db: Session, id_usuario: int) -> Usuario:
    usuario = db.get(Usuario, id_usuario)
    if usuario is None:
        raise NoEncontrado("Usuario no encontrado")
    return usuario


def listar(
    db: Session,
    pagina: Paginacion,
    rol: str | None = None,
    correo: str | None = None,
    email_verificado: str | None = None,
) -> Sequence[Usuario]:
    consulta = select(Usuario).order_by(Usuario.id_usuario)
    if rol:
        consulta = consulta.where(Usuario.rol == rol)
    if correo:
        consulta = consulta.where(Usuario.correo.ilike(f"%{correo}%"))
    if email_verificado:
        consulta = consulta.where(Usuario.email_verificado == email_verificado)
    return db.scalars(pagina.aplicar(consulta)).all()
