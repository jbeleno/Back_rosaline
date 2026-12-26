"""Tipos de campo que comparten los esquemas de varios dominios."""

from decimal import Decimal
from typing import Annotated

from pydantic import AfterValidator, EmailStr, Field, PlainSerializer, StringConstraints

# Un entero que no cabe en la columna es un dato que no vale, no un fallo de la base
Id = Annotated[int, Field(ge=1, le=2**31 - 1)]
Dinero = Annotated[
    Decimal,
    Field(max_digits=12, decimal_places=2),
    PlainSerializer(float, return_type=float, when_used="json"),
]
Correo = Annotated[EmailStr, Field(max_length=255)]
Texto = StringConstraints(min_length=1, max_length=255, strip_whitespace=True)
Nombre = Annotated[str, StringConstraints(min_length=1, max_length=100, strip_whitespace=True)]
Telefono = Annotated[
    str, StringConstraints(min_length=7, max_length=20, pattern=r"^\+?[\d\s()-]+$", strip_whitespace=True)
]
# Un campo de texto que se deja en blanco llega como «» y se guarda como nulo
Opcional = AfterValidator(lambda texto: texto or None)
Indicaciones = Annotated[
    Annotated[str, StringConstraints(max_length=255, strip_whitespace=True)] | None, Opcional
]
