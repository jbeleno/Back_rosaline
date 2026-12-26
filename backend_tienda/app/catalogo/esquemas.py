from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from .modelos import ACTIVO


def _no_vacio(texto: str) -> str:
    if not texto.strip():
        raise ValueError("Este campo es requerido y no puede estar vacío")
    return texto.strip()


Nombre = Annotated[str, StringConstraints(min_length=1, max_length=255, strip_whitespace=True)]
# null se admite y equivale a "activo"
Estado = Annotated[
    Annotated[str, Field(pattern="^(activo|inactivo)$")] | None,
    AfterValidator(lambda estado: estado or ACTIVO),
]


class CategoriaBase(BaseModel):
    descripcion_corta: Annotated[str, StringConstraints(min_length=1, max_length=200, strip_whitespace=True)]
    descripcion_larga: Annotated[str, Field(max_length=1000)] | None = None
    estado: Estado = ACTIVO
    nombre: Nombre


class CategoriaCreate(CategoriaBase):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "nombre": "Pasteles",
                "descripcion_corta": "Deliciosos pasteles artesanales",
                "descripcion_larga": "Nuestra selección de pasteles incluye opciones para todos los gustos",
                "estado": "activo",
            }
        }
    )


class Categoria(CategoriaBase):
    model_config = ConfigDict(from_attributes=True)

    id_categoria: int


class ProductoBase(BaseModel):
    id_categoria: int = Field(gt=0, description="ID de la categoría")
    nombre: Nombre
    descripcion: Annotated[str, Field(min_length=1, max_length=2000), AfterValidator(_no_vacio)]
    cantidad: int = Field(ge=0, description="Cantidad en inventario")
    precio: Annotated[float, AfterValidator(lambda precio: round(precio, 2))] = Field(
        gt=0, le=999999.99, description="Precio del producto"
    )
    imagen_url: Annotated[str, Field(max_length=500)] | None = None
    estado: Estado = ACTIVO


class ProductoCreate(ProductoBase):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id_categoria": 1,
                "nombre": "Pastel de Chocolate",
                "descripcion": "Delicioso pastel de chocolate con crema",
                "cantidad": 10,
                "precio": 25.99,
                "imagen_url": "https://ejemplo.com/pastel-chocolate.jpg",
                "estado": "activo",
            }
        }
    )


class Producto(ProductoBase):
    model_config = ConfigDict(from_attributes=True)

    id_producto: int
    categoria: Categoria
