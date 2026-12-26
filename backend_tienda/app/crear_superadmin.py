"""
Crea el primer super_admin, o asciende una cuenta existente:
`python -m app.crear_superadmin correo@dominio.com`.

La contraseña sale de SUPERADMIN_PASSWORD o se pregunta. También se aplica a una cuenta
que ya exista, para que no la conserve quien la haya registrado antes con ese correo.
"""

import os
import sys
from getpass import getpass

from pydantic import ValidationError
from sqlalchemy.orm import Session

from .modelos import Usuario
from .nucleo.base_datos import SessionLocal
from .usuarios import cuentas
from .usuarios.esquemas import Credenciales
from .usuarios.modelos import Rol


def crear_superadmin(db: Session, correo: str, contraseña: str) -> Usuario:
    datos = Credenciales(correo=correo, contraseña=contraseña)
    return cuentas.crear_o_ascender(db, datos.correo, datos.contraseña, Rol.super_admin)


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("Uso: python -m app.crear_superadmin correo@dominio.com")
    contraseña = os.getenv("SUPERADMIN_PASSWORD") or getpass("Contraseña (mínimo 8 caracteres): ")
    with SessionLocal() as db:
        try:
            usuario = crear_superadmin(db, sys.argv[1], contraseña)
        except ValidationError as error:
            sys.exit("\n".join(fallo["msg"] for fallo in error.errors()))
        print(f"{usuario.correo} es super_admin")


if __name__ == "__main__":
    main()
