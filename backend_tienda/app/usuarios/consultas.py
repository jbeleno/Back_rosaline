from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..nucleo.errores import NoEncontrado
from ..nucleo.paginacion import Paginacion
from .modelos import Rol, Usuario


def por_correo(db: Session, correo: str) -> Usuario | None:
    return db.scalar(select(Usuario).where(func.lower(Usuario.correo) == correo.lower()))


def obtener(db: Session, id_usuario: int) -> Usuario:
    usuario = db.get(Usuario, id_usuario)
    if usuario is None:
        raise NoEncontrado("Esa cuenta no existe")
    return usuario


def listar(db: Session, pagina: Paginacion, rol: Rol | None, buscar: str | None) -> dict[str, Any]:
    consulta = select(Usuario).order_by(Usuario.id_usuario.desc())
    if rol:
        consulta = consulta.where(Usuario.rol == rol)
    if buscar:
        consulta = consulta.where(Usuario.correo.icontains(buscar.strip(), autoescape=True))
    return pagina.listar(db, consulta)
