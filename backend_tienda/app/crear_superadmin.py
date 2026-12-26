"""
Crea el primer super_admin, o asciende una cuenta existente:
`python -m app.crear_superadmin correo@dominio.com`.

La contraseña sale de SUPERADMIN_PASSWORD o se pregunta. También se aplica a una cuenta
que ya exista, para que no la conserve quien la haya registrado antes con ese correo.
"""

import os
import sys
from getpass import getpass

from sqlalchemy.orm import Session

from . import crud, schemas
from .auth import hash_password
from .database import SessionLocal


def crear_superadmin(db: Session, correo: str, contraseña: str):
    datos = schemas.UsuarioCreate(correo=correo, contraseña=contraseña)
    usuario = crud.get_usuario_por_correo(db, datos.correo)
    if usuario is None:
        usuario = crud.crear_usuario(db, datos, rol="super_admin")
    else:
        usuario.rol = "super_admin"
        usuario.contraseña = hash_password(datos.contraseña)
    usuario.email_verificado = "S"
    usuario.token_confirmacion = None
    usuario.token_confirmacion_expira = None
    db.commit()
    return usuario


def main():
    if len(sys.argv) != 2:
        sys.exit("Uso: python -m app.crear_superadmin correo@dominio.com")
    contraseña = os.getenv("SUPERADMIN_PASSWORD") or getpass("Contraseña (mínimo 8 caracteres): ")
    with SessionLocal() as db:
        usuario = crear_superadmin(db, sys.argv[1], contraseña)
        print(f"{usuario.correo} es super_admin")


if __name__ == "__main__":
    main()
