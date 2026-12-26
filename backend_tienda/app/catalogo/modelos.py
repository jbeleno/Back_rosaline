from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Index, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..nucleo.base_datos import Base

ACTIVO = "activo"


class Categoria(Base):
    __tablename__ = "categorias"
    __table_args__ = (CheckConstraint("estado IN ('activo', 'inactivo')", name="check_categoria_estado"),)

    id_categoria: Mapped[int] = mapped_column(primary_key=True, index=True)
    nombre: Mapped[str] = mapped_column(String(255))
    descripcion_corta: Mapped[str] = mapped_column(String(255))
    descripcion_larga: Mapped[str | None] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(String(20), default=ACTIVO, index=True, nullable=True)


class Producto(Base):
    __tablename__ = "productos"
    __table_args__ = (
        CheckConstraint("precio > 0", name="check_precio_positivo"),
        CheckConstraint("cantidad >= 0", name="check_cantidad_no_negativa"),
        CheckConstraint("estado IN ('activo', 'inactivo')", name="check_producto_estado"),
        Index("idx_producto_categoria_estado", "id_categoria", "estado"),
    )

    id_producto: Mapped[int] = mapped_column(primary_key=True, index=True)
    id_categoria: Mapped[int] = mapped_column(ForeignKey("categorias.id_categoria"), index=True)
    nombre: Mapped[str] = mapped_column(String(255))
    descripcion: Mapped[str] = mapped_column(Text)
    cantidad: Mapped[int] = mapped_column(default=0)
    precio: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    imagen_url: Mapped[str | None] = mapped_column(String(255))
    estado: Mapped[str] = mapped_column(String(20), default=ACTIVO, index=True, nullable=True)

    categoria: Mapped[Categoria] = relationship(lazy="joined", innerjoin=True)
