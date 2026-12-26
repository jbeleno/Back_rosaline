"""Tipos de campo que comparten los esquemas de varios dominios."""

from decimal import Decimal
from typing import Annotated

from pydantic import AfterValidator, EmailStr, Field, PlainSerializer, StringConstraints

# Sin caracteres de control: PostgreSQL no guarda el nulo y un salto de línea no pinta nada en un nombre
UNA_LINEA = r"^[^\x00-\x1f\x7f]*$"
VARIAS_LINEAS = r"^[^\x00-\x08\x0b\x0c\x0e-\x1f\x7f]*$"


def linea(maximo: int, *, minimo: int = 1) -> StringConstraints:
    return StringConstraints(min_length=minimo, max_length=maximo, strip_whitespace=True, pattern=UNA_LINEA)


def parrafo(maximo: int, *, minimo: int = 1) -> StringConstraints:
    return StringConstraints(
        min_length=minimo, max_length=maximo, strip_whitespace=True, pattern=VARIAS_LINEAS
    )


# Un entero que no cabe en la columna es un dato que no vale, no un fallo de la base
Id = Annotated[int, Field(ge=1, le=2**31 - 1)]
Dinero = Annotated[
    Decimal,
    Field(max_digits=12, decimal_places=2),
    PlainSerializer(float, return_type=float, when_used="json"),
]
Correo = Annotated[EmailStr, Field(max_length=255)]
Nombre = Annotated[str, linea(100)]
Telefono = Annotated[
    str, StringConstraints(min_length=7, max_length=20, pattern=r"^\+?[\d ()-]+$", strip_whitespace=True)
]
# Un campo de texto que se deja en blanco llega como «» y se guarda como nulo
Opcional = AfterValidator(lambda texto: texto or None)
Indicaciones = Annotated[Annotated[str, linea(255, minimo=0)] | None, Opcional]
