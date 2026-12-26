from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from .datos import Persona


def direcciones(respuesta) -> list[tuple[str, bool]]:
    return [(d["direccion"], d["principal"]) for d in respuesta.json()["cliente"]["direcciones"]]


def test_siempre_hay_una_sola_direccion_principal(laura: Persona) -> None:
    api = laura.navegador
    api.post("/perfil/direcciones", json={"direccion": "Calle 1 # 2-3"})
    segunda = api.post("/perfil/direcciones", json={"direccion": "Calle 4 # 5-6", "principal": True})
    assert segunda.status_code == 201
    assert direcciones(segunda) == [("Calle 4 # 5-6", True), ("Calle 1 # 2-3", False)]

    principal = segunda.json()["cliente"]["direcciones"][0]["id_direccion"]
    assert direcciones(api.delete(f"/perfil/direcciones/{principal}")) == [("Calle 1 # 2-3", True)]


def test_cambiar_una_direccion_no_la_deja_sin_principal(laura: Persona) -> None:
    creada = laura.navegador.post("/perfil/direcciones", json={"direccion": "Calle 1 # 2-3"}).json()
    ruta = f"/perfil/direcciones/{creada['cliente']['direcciones'][0]['id_direccion']}"
    cambiada = laura.navegador.put(ruta, json={"direccion": "Calle 9 # 9-9", "indicaciones": "  "})
    assert direcciones(cambiada) == [("Calle 9 # 9-9", True)]
    assert cambiada.json()["cliente"]["direcciones"][0]["indicaciones"] is None


def test_no_se_toca_la_direccion_de_otra_persona(laura: Persona, otra: Persona) -> None:
    creada = laura.navegador.post("/perfil/direcciones", json={"direccion": "Calle 1 # 2-3"}).json()
    ruta = f"/perfil/direcciones/{creada['cliente']['direcciones'][0]['id_direccion']}"
    assert otra.navegador.put(ruta, json={"direccion": "Calle 9 # 9-9"}).status_code == 404
    assert otra.navegador.delete(ruta).status_code == 404


def test_hay_un_tope_de_direcciones(laura: Persona) -> None:
    codigos = [
        laura.navegador.post("/perfil/direcciones", json={"direccion": f"Calle {n} # 1-1"}).status_code
        for n in range(11)
    ]
    assert codigos == [201] * 10 + [400]


def test_la_administracion_no_tiene_perfil_hasta_que_lo_rellena(admin: Persona) -> None:
    assert admin.navegador.get("/perfil").json()["cliente"] is None
    assert admin.navegador.post("/perfil/direcciones", json={"direccion": "Calle 1"}).status_code == 400
    guardado = admin.navegador.put("/perfil", json={"nombre": " Rosa ", "apellido": "Lina"}).json()
    assert guardado["cliente"]["nombre"] == "Rosa"


def test_una_direccion_antigua_se_lee_aunque_hoy_no_valiera(laura: Persona, db: Session) -> None:
    antigua = "INSERT INTO direcciones (id_cliente, direccion, principal) SELECT id_cliente, :vieja, true"
    db.execute(text(f"{antigua} FROM clientes"), {"vieja": "K 1\nC"})
    db.commit()
    assert direcciones(laura.navegador.get("/perfil")) == [("K 1\nC", True)]


def test_telefono_no_valido(laura: Persona) -> None:
    cuerpo = {"nombre": "Laura", "apellido": "Prueba", "telefono": "no es un teléfono"}
    respuesta = laura.navegador.put("/perfil", json=cuerpo)
    assert respuesta.status_code == 422
    assert respuesta.json()["errores"][0]["campo"] == "telefono"


def test_la_administracion_busca_y_corrige_clientes(admin: Persona, laura: Persona, otra: Persona) -> None:
    encontrados = admin.navegador.get("/admin/clientes", params={"buscar": "laura pru"}).json()["datos"]
    assert [c["correo"] for c in encontrados] == [laura.correo]
    ruta = f"/admin/clientes/{encontrados[0]['id_cliente']}"
    corregido = admin.navegador.put(ruta, json={"nombre": "Laura", "apellido": "Gómez"})
    assert corregido.json()["apellido"] == "Gómez"


def test_buscar_un_porcentaje_no_es_un_comodin(admin: Persona, laura: Persona) -> None:
    assert admin.navegador.get("/admin/clientes", params={"buscar": "%"}).json()["total"] == 0


def test_perfil_pide_sesion(cliente: TestClient) -> None:
    assert cliente.get("/perfil").status_code == 401
