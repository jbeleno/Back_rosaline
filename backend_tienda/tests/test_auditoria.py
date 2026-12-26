from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.catalogo.modelos import Producto

from .datos import CLAVE, Mensaje, Persona, comprar


def cambios(admin: Persona, **filtros: object) -> list[dict]:
    return admin.navegador.get("/admin/auditoria", params=filtros).json()["datos"]


def test_anota_quien_que_y_desde_donde(admin: Persona, galleta: Producto) -> None:
    ruta = f"/admin/productos/{galleta.id_producto}/existencias"
    admin.navegador.post(ruta, json={"cambio": 3})
    fila = cambios(admin, tabla="productos", registro=galleta.id_producto)[0]
    assert (fila["accion"], fila["cambios"]) == ("UPDATE", {"existencias": 8})
    assert (fila["usuario_id"], fila["usuario_email"]) == (admin.id_usuario, admin.correo)
    assert (fila["ip_address"], fila["endpoint"]) == ("testclient", f"POST {ruta}")


def test_el_contexto_no_pasa_de_una_peticion_a_otra(
    admin: Persona, cliente: TestClient, galleta: Producto
) -> None:
    admin.navegador.post(f"/admin/productos/{galleta.id_producto}/existencias", json={"cambio": 1})
    comprar(cliente, (galleta, 1))
    fila = cambios(admin, tabla="pedidos")[0]
    assert (fila["usuario_id"], fila["endpoint"]) == (None, "POST /pedidos")


def test_el_alta_de_una_cuenta_dice_desde_donde(
    admin: Persona, cliente: TestClient, buzon: list[Mensaje]
) -> None:
    cliente.post("/registro", json={"nombre": "Ana", "apellido": "Ruiz", "correo": "ana@ejemplo.com"})
    fila = cambios(admin, tabla="clientes")[0]
    assert (fila["ip_address"], fila["endpoint"]) == ("testclient", "POST /registro")


def test_recoge_lo_que_se_cambia_sin_pasar_por_la_api(admin: Persona, galleta: Producto, db: Session) -> None:
    db.connection().exec_driver_sql("UPDATE productos SET precio = 1")
    db.commit()
    fila = cambios(admin, tabla="productos")[0]
    assert (fila["cambios"], fila["usuario_id"], fila["endpoint"]) == ({"precio": 1.0}, None, None)


def test_nunca_guarda_la_contraseña(admin: Persona, laura: Persona, db: Session) -> None:
    laura.navegador.put("/usuarios/yo/contraseña", json={"actual": CLAVE, "nueva": "OtraClave456"})
    todo = db.scalar(text("SELECT string_agg(to_jsonb(a)::text, '') FROM audit_log a"))
    assert '"contraseña":' not in todo
    assert "$2b$" not in todo
    fila = cambios(admin, tabla="usuarios", registro=laura.id_usuario)[0]
    assert list(fila["cambios"]) == ["sesiones_desde"]


def test_borrar_guarda_como_estaba(admin: Persona, galleta: Producto) -> None:
    admin.navegador.delete(f"/admin/productos/{galleta.id_producto}")
    fila = cambios(admin, accion="DELETE")[0]
    assert (fila["datos_anteriores"]["nombre"], fila["datos_nuevos"]) == ("Oreo", None)


def test_un_cambio_que_no_cambia_nada_no_se_anota(galleta: Producto, admin: Persona, db: Session) -> None:
    antes = len(cambios(admin, tabla="productos"))
    db.connection().exec_driver_sql("UPDATE productos SET precio = precio")
    db.commit()
    assert len(cambios(admin, tabla="productos")) == antes


def test_filtros_por_fecha(admin: Persona, galleta: Producto) -> None:
    assert cambios(admin, tabla="productos", desde="2100-01-01T00:00:00Z") == []
    assert (
        len(cambios(admin, tabla="productos", hasta="2100-01-01T00:00:00Z", desde="2000-01-01T00:00:00Z"))
        == 1
    )
    sin_zona = admin.navegador.get("/admin/auditoria", params={"desde": "2100-01-01T00:00:00"})
    assert sin_zona.status_code == 422
