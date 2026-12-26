"""Lo que casi todas las pruebas necesitan crear o pedir."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Any, NamedTuple
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.catalogo.modelos import Categoria, Producto
from app.clientes import servicio as clientes
from app.clientes.esquemas import DatosCliente
from app.main import app
from app.usuarios import cuentas, tokens
from app.usuarios.modelos import Rol

CLAVE = "UnaClaveLarga123"


class Mensaje(NamedTuple):
    para: str
    asunto: str
    parrafos: list[str]
    destacado: str | None


@dataclass
class Persona:
    id_usuario: int
    correo: str
    navegador: TestClient


def navegador(token: str) -> TestClient:
    return TestClient(app, headers={"Authorization": f"Bearer {token}"})


def persona(db: Session, correo: str, rol: str = "cliente") -> Persona:
    usuario = cuentas.crear_o_ascender(db, correo, CLAVE, Rol(rol))
    if rol == "cliente":
        nombre = correo.split("@")[0].capitalize()
        clientes.guardar_perfil(db, usuario.id_usuario, DatosCliente(nombre=nombre, apellido="Prueba"))
    return Persona(usuario.id_usuario, usuario.correo, navegador(tokens.emitir(usuario.id_usuario)))


def producto(
    db: Session,
    categoria: Categoria,
    nombre: str,
    precio: str,
    existencias: int = 0,
    dias_antelacion: int = 0,
) -> Producto:
    fila = Producto(
        id_categoria=categoria.id_categoria,
        nombre=nombre,
        descripcion=nombre,
        precio=Decimal(precio),
        existencias=existencias,
        dias_antelacion=dias_antelacion,
        activo=True,
    )
    db.add(fila)
    db.commit()
    return fila


def compra(quien: TestClient, *lineas: tuple[Producto, int], **cambios: Any) -> dict[str, Any]:
    """El cuerpo de un pedido válido para la primera franja libre."""
    dias = quien.get(
        "/entregas", params={"dias_antelacion": max(p.dias_antelacion for p, _ in lineas)}
    ).json()
    dia = dias[1]
    a_domicilio = cambios.get("modalidad") == "domicilio"
    total = sum((p.precio * cantidad for p, cantidad in lineas), Decimal("2.50" if a_domicilio else "0"))
    return {
        "clave": str(uuid4()),
        "lineas": [{"id_producto": p.id_producto, "cantidad": cantidad} for p, cantidad in lineas],
        "nombre": "Laura Prueba",
        "correo": "laura@ejemplo.com",
        "telefono": "300 123 4567",
        "modalidad": "recogida",
        "entrega_fecha": dia["fecha"],
        "entrega_desde": dia["franjas"][0]["desde"],
        "metodo_pago": "efectivo",
        "total_esperado": str(total),
    } | cambios


def comprar(quien: TestClient, *lineas: tuple[Producto, int], **cambios: Any) -> dict[str, Any]:
    respuesta = quien.post("/pedidos", json=compra(quien, *lineas, **cambios))
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()


def quedan(db: Session, fila: Producto) -> int:
    db.rollback()
    db.refresh(fila)
    return fila.existencias
