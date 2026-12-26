from pydantic import BaseModel
from sqlalchemy.orm import Session

from .base_datos import Base


def borrar[E: BaseModel](db: Session, registro: Base, esquema: type[E]) -> E:
    """Borra y devuelve la copia que se envía al cliente: después del commit ya no se puede leer."""
    copia = esquema.model_validate(registro)
    db.delete(registro)
    db.commit()
    return copia
