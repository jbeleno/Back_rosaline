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

from .modelos import Usuario
from .nucleo.base_datos import SessionLocal
from .usuarios import claves, consultas, cuentas
from .usuarios.esquemas import UsuarioCreate
from .usuarios.modelos import Rol


def crear_superadmin(db: Session, correo: str, contraseña: str) -> Usuario:
    datos = UsuarioCreate(correo=correo, contraseña=contraseña)
    usuario = consultas.por_correo(db, datos.correo)
    if usuario is None:
        usuario, _ = cuentas.crear(db, datos.correo, datos.contraseña)
    else:
        usuario.contraseña = claves.cifrar(datos.contraseña)
    usuario.rol = Rol.super_admin
    usuario.email_verificado = "S"
    usuario.token_confirmacion = None
    usuario.token_confirmacion_expira = None
    db.commit()
    return usuario


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("Uso: python -m app.crear_superadmin correo@dominio.com")
    contraseña = os.getenv("SUPERADMIN_PASSWORD") or getpass("Contraseña (mínimo 8 caracteres): ")
    with SessionLocal() as db:
        usuario = crear_superadmin(db, sys.argv[1], contraseña)
        print(f"{usuario.correo} es super_admin")


if __name__ == "__main__":
    main()
