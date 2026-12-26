from decimal import Decimal

from sqlalchemy import ARRAY, CheckConstraint, ForeignKey, SmallInteger, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..nucleo.base_datos import Base


class Categoria(Base):
    __tablename__ = "categorias"

    id_categoria: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(255))
    descripcion_corta: Mapped[str] = mapped_column(String(255))
    descripcion_larga: Mapped[str | None] = mapped_column(Text)
    activa: Mapped[bool] = mapped_column(default=True)


class Producto(Base):
    """
    Sin días de antelación es de vitrina: venderlo descuenta existencias.
    Con antelación se hace por encargo y lo que lo limita es el cupo del día.
    """

    __tablename__ = "productos"
    __table_args__ = (
        CheckConstraint("precio > 0", name="check_precio_positivo"),
        CheckConstraint("existencias >= 0", name="check_existencias_no_negativas"),
        CheckConstraint("dias_antelacion BETWEEN 0 AND 30", name="check_dias_antelacion"),
    )

    id_producto: Mapped[int] = mapped_column(primary_key=True)
    id_categoria: Mapped[int] = mapped_column(ForeignKey("categorias.id_categoria"), index=True)
    nombre: Mapped[str] = mapped_column(String(255))
    descripcion: Mapped[str] = mapped_column(Text)
    precio: Mapped[Decimal]
    existencias: Mapped[int] = mapped_column(default=0)
    dias_antelacion: Mapped[int] = mapped_column(default=0)
    imagen_url: Mapped[str | None] = mapped_column(String(500))
    # Los anchos en los que se guardó la foto; vacío si está alojada fuera
    imagen_anchos: Mapped[list[int] | None] = mapped_column(ARRAY(SmallInteger))
    activo: Mapped[bool] = mapped_column(default=True)

    categoria: Mapped[Categoria] = relationship(lazy="joined", innerjoin=True)

    @property
    def por_encargo(self) -> bool:
        return self.dias_antelacion > 0
