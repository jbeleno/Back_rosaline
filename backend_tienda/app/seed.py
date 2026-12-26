"""
Datos de ejemplo para probar la tienda en local: `python -m app.seed`.

Solo escribe en una base sin usuarios, porque crea cuentas con contraseñas públicas.
"""

import os

from sqlalchemy.orm import Session

from . import crud, models, schemas
from .database import SessionLocal, engine

ADMIN = ("admin@example.com", "AdminLocal123!")
CLIENTE = ("usuario.prueba@ejemplo.com", "PasswordSeguro123!")

# El orden fija los ids 1 y 2 que usa el menú del frontend
# Imagen que sirve el propio frontend en local
IMAGEN = f"{os.getenv('FRONTEND_URL', 'http://localhost:3000')}/img/logo.png"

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


def _usuario(db: Session, credenciales: tuple[str, str], rol: str) -> models.Usuario:
    correo, clave = credenciales
    usuario = crud.crear_usuario(db, schemas.UsuarioCreate(correo=correo, contraseña=clave), rol=rol)
    usuario.email_verificado = "S"
    db.commit()
    return usuario


def sembrar(db: Session) -> bool:
    if db.query(models.Usuario).first():
        return False

    _usuario(db, ADMIN, "super_admin")
    cliente = _usuario(db, CLIENTE, "cliente")
    crud.crear_cliente(db, schemas.ClienteCreate(
        id_usuario=cliente.id_usuario,
        nombre="NombrePrueba",
        apellido="ApellidoPrueba",
        telefono="300 000 0000",
        direccion="Calle 1 # 2-3, Neiva",
    ))

    ids = {
        nombre: crud.crear_categoria(
            db, schemas.CategoriaCreate(nombre=nombre, descripcion_corta=descripcion)
        ).id_categoria
        for nombre, descripcion in CATEGORIAS.items()
    }
    for categoria, nombre, descripcion, precio in PRODUCTOS:
        crud.crear_producto(db, schemas.ProductoCreate(
            id_categoria=ids[categoria], nombre=nombre, descripcion=descripcion, cantidad=100, precio=precio,
            imagen_url=IMAGEN,
        ))
    return True


def main() -> None:
    # Las migraciones son de PostgreSQL; en SQLite las tablas salen de los modelos
    if engine.dialect.name == "sqlite":
        models.Base.metadata.create_all(bind=engine)

    with SessionLocal() as db:
        if not sembrar(db):
            print("La base ya tiene usuarios: no se ha escrito nada.")
            return
    print(f"Datos de ejemplo creados.\n  admin:   {ADMIN[0]} / {ADMIN[1]}\n  cliente: {CLIENTE[0]} / {CLIENTE[1]}")


if __name__ == "__main__":
    main()
