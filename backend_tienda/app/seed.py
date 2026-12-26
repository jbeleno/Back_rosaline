"""
Datos de ejemplo para probar la tienda en local: `python -m app.seed`.

Solo escribe en una base sin usuarios, porque crea cuentas con contraseñas públicas.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from .catalogo import servicio as catalogo
from .catalogo.esquemas import CategoriaCreate, ProductoCreate
from .clientes import servicio as clientes
from .clientes.esquemas import ClienteCreate
from .modelos import Base, Usuario
from .nucleo.ajustes import ajustes
from .nucleo.base_datos import SessionLocal, engine
from .usuarios import cuentas
from .usuarios.modelos import Rol

ADMIN = ("admin@example.com", "AdminLocal123!")
CLIENTE = ("usuario.prueba@ejemplo.com", "PasswordSeguro123!")

# El orden fija los ids 1 y 2 que usa el menú del frontend
CATEGORIAS = {
    "Tradicional": "Galletas y postres de siempre",
    "Saludable": "Opciones con ingredientes integrales",
}
PRODUCTOS = [
    ("Tradicional", "Oreo", "Galleta rellena con trozos de galleta Oreo", 3.50),
    ("Tradicional", "Chips de chocolate", "Galleta clásica con chips de chocolate", 3.00),
    ("Tradicional", "Red velvet", "Galleta red velvet con chocolate blanco", 3.75),
    ("Saludable", "Galleta saludable con harina de almendras y coco", "Sin harina de trigo", 4.00),
    ("Saludable", "Avena y pasas", "Galleta de avena integral con uvas pasas", 3.25),
]


def _cuenta(db: Session, credenciales: tuple[str, str], rol: Rol) -> Usuario:
    usuario, _ = cuentas.crear(db, *credenciales, rol)
    usuario.email_verificado = "S"
    db.commit()
    return usuario


def sembrar(db: Session) -> bool:
    if db.scalar(select(Usuario.id_usuario).limit(1)):
        return False

    _cuenta(db, ADMIN, Rol.super_admin)
    cliente = _cuenta(db, CLIENTE, Rol.cliente)
    clientes.crear(
        db,
        ClienteCreate(
            id_usuario=cliente.id_usuario,
            nombre="NombrePrueba",
            apellido="ApellidoPrueba",
            telefono="300 000 0000",
            direccion="Calle 1 # 2-3, Neiva",
        ),
    )

    ids = {
        nombre: catalogo.crear_categoria(
            db, CategoriaCreate(nombre=nombre, descripcion_corta=corta)
        ).id_categoria
        for nombre, corta in CATEGORIAS.items()
    }
    imagen = f"{ajustes().frontend_url}/img/logo.png"
    for categoria, nombre, descripcion, precio in PRODUCTOS:
        catalogo.crear_producto(
            db,
            ProductoCreate(
                id_categoria=ids[categoria],
                nombre=nombre,
                descripcion=descripcion,
                cantidad=100,
                precio=precio,
                imagen_url=imagen,
            ),
        )
    return True


def main() -> None:
    # Las migraciones son de PostgreSQL; en SQLite las tablas salen de los modelos
    if engine.dialect.name == "sqlite":
        Base.metadata.create_all(bind=engine)

    with SessionLocal() as db:
        if not sembrar(db):
            print("La base ya tiene usuarios: no se ha escrito nada.")
            return
    print("Datos de ejemplo creados.")
    print(f"  admin:   {ADMIN[0]} / {ADMIN[1]}")
    print(f"  cliente: {CLIENTE[0]} / {CLIENTE[1]}")


if __name__ == "__main__":
    main()
