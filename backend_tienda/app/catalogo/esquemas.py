from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from ..nucleo.tipos import Dinero, Id, Opcional, linea, parrafo

Precio = Annotated[Decimal, Field(gt=0, le=99_999_999, max_digits=12, decimal_places=2)]
Texto = Annotated[str, linea(255)]
Descripcion = Annotated[str, parrafo(2000)]
Direccion = Annotated[
    Annotated[str, StringConstraints(max_length=500, pattern=r"^((https?:/)?/[^\s\x00-\x1f\x7f]+)?$")] | None,
    Opcional,
]


class DatosCategoria(BaseModel):
    nombre: Texto
    descripcion_corta: Texto
    descripcion_larga: Annotated[Annotated[str, parrafo(2000, minimo=0)] | None, Opcional] = None
    activa: bool = True


class Categoria(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_categoria: int
    nombre: str
    descripcion_corta: str
    descripcion_larga: str | None
    activa: bool


class DatosProducto(BaseModel):
    """Las existencias no están aquí: se cambian sumando o restando, para no pisar una venta."""

    id_categoria: Id
    nombre: Texto
    descripcion: Descripcion
    precio: Precio
    dias_antelacion: Annotated[int, Field(ge=0, le=30)] = 0
    imagen_url: Direccion = None
    activo: bool = True


class ProductoNuevo(DatosProducto):
    existencias: Annotated[int, Field(ge=0, le=100_000)] = 0


class CambioDeExistencias(BaseModel):
    cambio: Annotated[int, Field(ge=-100_000, le=100_000, description="Unidades que entran o que salen")]


class Producto(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_producto: int
    id_categoria: int
    nombre: str
    descripcion: str
    precio: Dinero
    existencias: int = Field(description="Solo limitan la venta si no es por encargo")
    dias_antelacion: int = Field(description="0 es de vitrina; más, se hace por encargo")
    imagen_url: str | None
    imagen_anchos: list[int] | None = Field(description="Cambia el número antes de `.webp` para pedir otro")
    activo: bool
