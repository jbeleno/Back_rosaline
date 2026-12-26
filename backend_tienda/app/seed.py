"""
Datos de ejemplo para probar la tienda en local: `python -m app.seed`.

Solo escribe en una base sin usuarios, porque crea cuentas con contraseñas públicas.
"""

from decimal import Decimal
from pathlib import Path
from typing import NamedTuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from .catalogo import servicio as catalogo
from .catalogo.esquemas import DatosCategoria, ProductoNuevo
from .clientes import servicio as clientes
from .clientes.esquemas import DatosCliente, DatosDireccion
from .modelos import Usuario
from .nucleo.ajustes import ajustes
from .nucleo.base_datos import SessionLocal
from .usuarios import cuentas
from .usuarios.modelos import Rol

ADMIN = ("admin@example.com", "AdminLocal123!")
CLIENTE = ("usuario.prueba@ejemplo.com", "PasswordSeguro123!")
FOTOS = Path(__file__).parent / "seed_fotos"


class Muestra(NamedTuple):
    foto: str
    nombre: str
    descripcion: str
    pesos: int
    dolares: str
    existencias: int = 0
    dias_antelacion: int = 0


CATEGORIAS = {
    "Tradicional": (
        "Los sabores de siempre, con mantequilla de verdad",
        "Galletas, brownies y pasteles de receta casera, hechos con mantequilla, harina y azúcar.",
        [
            Muestra("red-velvet", "Red velvet", "Suave, con cacao y chispas de chocolate blanco.", 9000, "3.75", 18),
            Muestra("oreo", "Oreo", "Masa con trozos de galleta Oreo y una entera encima.", 8500, "3.50", 24),
            Muestra("nutella", "Nutella", "Rellena de Nutella, con hilos de chocolate por encima.", 9000, "3.75", 12),
            Muestra("chips", "Chips de chocolate", "La clásica, cargada de chips de chocolate.", 8500, "3.00", 30),
            Muestra("brownie", "Brownie", "Denso y húmedo por dentro, crujiente por fuera.", 8500, "3.50", 10),
            Muestra("brookie", "Brookie", "Mitad brownie, mitad galleta, en la misma porción.", 7500, "3.25", 4),
            Muestra("pastel-chocolate", "Pastel de chocolate 53 % (porción)", "Tres capas de bizcocho con ganache.", 9000, "3.75", 6),
            Muestra("pastel-red-velvet", "Pastel red velvet (porción)", "Bizcocho rojo con crema de queso.", 9000, "3.75"),
            Muestra("brookie-caja", "Brookie (caja de 3)", "Tres porciones en caja, para llevar o regalar.", 28000, "9.50", 0, 1),
            Muestra("cupcakes", "Cupcakes (caja de 4)", "Decorados a mano. Cuéntanos los colores en la nota del pedido.", 20000, "12.00", 0, 2),
        ],
    ),
    "Saludable": (
        "Endulzada con alulosa y con harinas integrales",
        "Repostería sin azúcar añadido, con harinas integrales y grasas saludables.",
        [
            Muestra("almendras", "Galleta de almendras y coco", "Con harina de almendras y coco, sin harina de trigo.", 15000, "4.00", 8),
            Muestra("brownie-aguacate", "Brownie de aguacate hass (caja de 4)", "Corazones de brownie con aguacate en lugar de mantequilla.", 40000, "14.00", 0, 2),
        ],
    ),
}  # fmt: skip


def _precio(muestra: Muestra) -> Decimal:
    return Decimal(muestra.pesos if ajustes().moneda == "COP" else muestra.dolares)


def _cuentas(db: Session) -> None:
    cuentas.crear_o_ascender(db, *ADMIN, Rol.super_admin)
    usuario = cuentas.crear_o_ascender(db, *CLIENTE, Rol.cliente)
    datos = DatosCliente(nombre="Laura", apellido="Prueba", telefono="300 000 0000")
    cliente = clientes.guardar_perfil(db, usuario.id_usuario, datos)
    clientes.guardar_direccion(db, cliente, DatosDireccion(direccion="Calle 1 # 2-3, Neiva", principal=True))


def sembrar(db: Session) -> bool:
    if db.scalar(select(Usuario.id_usuario).limit(1)):
        return False
    _cuentas(db)
    for nombre, (corta, larga, muestras) in CATEGORIAS.items():
        datos = DatosCategoria(nombre=nombre, descripcion_corta=corta, descripcion_larga=larga)
        categoria = catalogo.guardar_categoria(db, datos)
        for muestra in muestras:
            producto = catalogo.crear_producto(
                db,
                ProductoNuevo(
                    id_categoria=categoria.id_categoria,
                    nombre=muestra.nombre,
                    descripcion=muestra.descripcion,
                    precio=_precio(muestra),
                    existencias=muestra.existencias,
                    dias_antelacion=muestra.dias_antelacion,
                ),
            )
            foto = (FOTOS / f"{muestra.foto}.webp").read_bytes()
            catalogo.poner_imagen(db, producto.id_producto, foto)
    return True


def main() -> None:
    with SessionLocal() as db:
        if not sembrar(db):
            print("La base ya tiene usuarios: no se ha escrito nada.")
            return
    print("Datos de ejemplo creados.")
    print(f"  admin:   {ADMIN[0]} / {ADMIN[1]}")
    print(f"  cliente: {CLIENTE[0]} / {CLIENTE[1]}")


if __name__ == "__main__":
    main()
