"""Registro, entrada, código por correo y contraseña."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app
from app.usuarios import consultas, intentos
from app.usuarios.modelos import Rol, Usuario

from .datos import CLAVE, Mensaje, Persona, navegador

NUEVA = {"nombre": "Ana", "apellido": "Ruiz", "telefono": "3001234567", "correo": "ana@ejemplo.com"}


def entrar(cliente: TestClient, correo: str, contraseña: str = CLAVE):
    return cliente.post("/login", json={"correo": correo, "contraseña": contraseña})


def entrar_con_pin(cliente: TestClient, correo: str, pin: str | None, contraseña: str = "OtraClave456"):
    cuerpo = {"correo": correo, "pin": pin, "contraseña": contraseña}
    return cliente.post("/usuarios/pin/entrar", json=cuerpo)


def test_registro_completo(cliente: TestClient, buzon: list[Mensaje]) -> None:
    assert cliente.post("/registro", json=NUEVA).status_code == 202
    assert entrar(cliente, NUEVA["correo"], "OtraClave456").status_code == 401

    respuesta = entrar_con_pin(cliente, NUEVA["correo"], buzon[0].destacado)
    assert respuesta.status_code == 200
    perfil = navegador(respuesta.json()["access_token"]).get("/perfil").json()
    assert perfil["cliente"]["nombre"] == "Ana"
    assert perfil["rol"] == "cliente"
    assert entrar(cliente, "ANA@ejemplo.com", "OtraClave456").status_code == 200


def test_registrar_un_correo_con_cuenta_no_lo_delata_ni_la_cambia(
    cliente: TestClient, buzon: list[Mensaje], laura: Persona
) -> None:
    nueva = cliente.post("/registro", json=NUEVA)
    repetida = cliente.post("/registro", json=NUEVA | {"correo": laura.correo, "nombre": "Intruso"})

    assert (repetida.status_code, repetida.json()) == (nueva.status_code, nueva.json())
    assert laura.navegador.get("/perfil").json()["cliente"]["nombre"] == "Laura"
    assert entrar(cliente, laura.correo).status_code == 200
    assert buzon[1].asunto == "Tu código para entrar"


def test_quien_registro_antes_un_correo_ajeno_no_se_queda_con_la_cuenta(
    cliente: TestClient, buzon: list[Mensaje], db: Session
) -> None:
    """La contraseña la pone quien recibe el código, no quien rellenó primero el formulario."""
    cliente.post("/registro", json=NUEVA | {"nombre": "Intruso"})
    assert consultas.por_correo(db, NUEVA["correo"]).contraseña is None
    cliente.post("/registro", json=NUEVA)
    token = entrar_con_pin(cliente, NUEVA["correo"], buzon[-1].destacado).json()["access_token"]
    assert navegador(token).get("/perfil").json()["cliente"]["nombre"] == "Ana"


def test_pedir_codigo_responde_lo_mismo_exista_o_no(
    cliente: TestClient, buzon: list[Mensaje], laura: Persona
) -> None:
    existe = cliente.post("/usuarios/pin", json={"correo": laura.correo})
    no_existe = cliente.post("/usuarios/pin", json={"correo": "nadie@ejemplo.com"})
    assert (existe.status_code, existe.json()) == (no_existe.status_code, no_existe.json())
    assert [mensaje.para for mensaje in buzon] == [laura.correo]


def test_entrar_no_distingue_correo_desconocido_de_contraseña_mala(
    cliente: TestClient, laura: Persona
) -> None:
    mala, desconocido = entrar(cliente, laura.correo, "mala"), entrar(cliente, "nadie@ejemplo.com", "mala")
    assert (
        (mala.status_code, mala.json()) == (desconocido.status_code, desconocido.json()) == (401, mala.json())
    )


def test_el_codigo_vale_una_vez_y_el_nuevo_anula_al_anterior(
    cliente: TestClient, buzon: list[Mensaje], laura: Persona
) -> None:
    for _ in range(2):
        cliente.post("/usuarios/pin", json={"correo": laura.correo})
    primero, segundo = (mensaje.destacado for mensaje in buzon)
    assert entrar_con_pin(cliente, laura.correo, primero).status_code == 400
    assert entrar_con_pin(cliente, laura.correo, segundo).status_code == 200
    assert entrar_con_pin(cliente, laura.correo, segundo).status_code == 400


def otro_codigo(bueno: str | None) -> str:
    return "00000000" if bueno != "00000000" else "11111111"


def test_tras_cinco_fallos_hay_que_pedir_otro_codigo(
    cliente: TestClient, buzon: list[Mensaje], laura: Persona
) -> None:
    cliente.post("/usuarios/pin", json={"correo": laura.correo})
    malo = otro_codigo(buzon[0].destacado)
    for _ in range(5):
        assert entrar_con_pin(cliente, laura.correo, malo).status_code == 400
    assert entrar_con_pin(cliente, laura.correo, buzon[0].destacado).status_code == 429
    cliente.post("/usuarios/pin", json={"correo": laura.correo})
    assert entrar_con_pin(cliente, laura.correo, buzon[1].destacado).status_code == 200


def test_fallar_codigos_de_otra_persona_no_le_anula_el_suyo(buzon: list[Mensaje], laura: Persona) -> None:
    atacante, duenya = TestClient(app, client=("198.51.100.7", 1)), TestClient(app, client=("203.0.113.9", 1))
    duenya.post("/usuarios/pin", json={"correo": laura.correo})
    for _ in range(8):
        entrar_con_pin(atacante, laura.correo, otro_codigo(buzon[0].destacado))
    assert entrar_con_pin(duenya, laura.correo, buzon[0].destacado).status_code == 200


def test_un_codigo_no_se_adivina_repartiendose_entre_redes(
    buzon: list[Mensaje], laura: Persona, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.usuarios import pines

    monkeypatch.setattr(pines, "FALLOS", 3)
    redes = [TestClient(app, client=(f"198.51.100.{n}", 1)) for n in range(4)]
    redes[0].post("/usuarios/pin", json={"correo": laura.correo})
    for navegador_ in redes[:3]:
        entrar_con_pin(navegador_, laura.correo, otro_codigo(buzon[0].destacado))
    assert entrar_con_pin(redes[3], laura.correo, buzon[0].destacado).status_code == 400


def test_el_codigo_caduca(
    cliente: TestClient, buzon: list[Mensaje], laura: Persona, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.usuarios import pines

    monkeypatch.setattr(pines, "VIDA", -pines.VIDA)
    cliente.post("/usuarios/pin", json={"correo": laura.correo})
    assert entrar_con_pin(cliente, laura.correo, buzon[0].destacado).status_code == 400


def test_fallar_con_el_correo_de_otra_persona_no_la_deja_fuera(laura: Persona) -> None:
    atacante, duenya = TestClient(app, client=("198.51.100.7", 1)), TestClient(app, client=("203.0.113.9", 1))
    codigos = [entrar(atacante, laura.correo, "mala").status_code for _ in range(7)]
    assert codigos == [401] * 5 + [429] * 2
    assert entrar(atacante, laura.correo).status_code == 429
    assert entrar(duenya, laura.correo).status_code == 200


def test_acertar_borra_los_fallos_anteriores(cliente: TestClient, laura: Persona) -> None:
    for _ in range(3):
        for _ in range(4):
            entrar(cliente, laura.correo, "mala")
        assert entrar(cliente, laura.correo).status_code == 200


def test_una_red_ipv6_cuenta_como_una_sola_direccion() -> None:
    assert intentos.red("2001:db8:1:2::1") == intentos.red("2001:db8:1:2:ffff::9")
    assert intentos.red("2001:db8:1:2::1") != intentos.red("2001:db8:1:3::1")
    assert intentos.red("192.0.2.1") == "192.0.2.1"
    assert intentos.red("testclient") == "testclient"


def test_cambiar_la_contraseña_cierra_las_demas_sesiones(cliente: TestClient, laura: Persona) -> None:
    otra_sesion = navegador(entrar(cliente, laura.correo).json()["access_token"])
    cuerpo = {"actual": CLAVE, "nueva": "OtraClave456"}
    respuesta = laura.navegador.put("/usuarios/yo/contraseña", json=cuerpo)
    assert respuesta.status_code == 200
    assert otra_sesion.get("/perfil").status_code == 401
    assert laura.navegador.get("/perfil").status_code == 401
    assert navegador(respuesta.json()["access_token"]).get("/perfil").status_code == 200


def test_cambiar_la_contraseña_pide_la_actual_y_limita_los_intentos(laura: Persona) -> None:
    cuerpo = {"actual": "mala", "nueva": "OtraClave456"}
    codigos = [laura.navegador.put("/usuarios/yo/contraseña", json=cuerpo).status_code for _ in range(11)]
    assert codigos == [400] * 10 + [429]


@pytest.mark.parametrize("token", ["basura", "", "eyJhbGciOiJub25lIn0.eyJzdWIiOiIxIn0."])
def test_un_token_que_no_vale_es_un_401(token: str) -> None:
    assert navegador(token).get("/perfil").status_code == 401


def test_una_cuenta_sin_confirmar_no_entra_aunque_acierte(
    cliente: TestClient, laura: Persona, db: Session
) -> None:
    db.get(Usuario, laura.id_usuario).verificado = False
    db.commit()
    respuesta = entrar(cliente, laura.correo)
    assert respuesta.status_code == 403
    assert respuesta.json()["sin_confirmar"] is True


@pytest.mark.parametrize("cuerpo", [{}, {"correo": 1, "contraseña": 2}, {"correo": "x", "contraseña": "y"}])
def test_un_cuerpo_mal_formado_es_un_422(cliente: TestClient, cuerpo: dict[str, object]) -> None:
    assert cliente.post("/login", json=cuerpo).status_code == 422


def test_roles(superadmin: Persona, admin: Persona, laura: Persona) -> None:
    ruta = f"/admin/usuarios/{laura.id_usuario}/rol"
    assert admin.navegador.put(ruta, json={"rol": "admin"}).status_code == 403
    assert superadmin.navegador.put(ruta, json={"rol": "admin"}).json()["rol"] == Rol.admin
    assert laura.navegador.get("/admin/usuarios").status_code == 200
    propia = f"/admin/usuarios/{superadmin.id_usuario}/rol"
    assert superadmin.navegador.put(propia, json={"rol": "cliente"}).status_code == 403


def test_borrar_cuentas(superadmin: Persona, admin: Persona, laura: Persona) -> None:
    assert admin.navegador.delete(f"/admin/usuarios/{superadmin.id_usuario}").status_code == 403
    assert admin.navegador.delete(f"/admin/usuarios/{admin.id_usuario}").status_code == 403
    assert admin.navegador.delete(f"/admin/usuarios/{laura.id_usuario}").status_code == 204
    assert laura.navegador.get("/perfil").status_code == 401
    assert admin.navegador.delete("/admin/usuarios/999").status_code == 404


def test_buscar_cuentas(admin: Persona, laura: Persona, otra: Persona) -> None:
    pagina = admin.navegador.get("/admin/usuarios", params={"buscar": "LAURA"}).json()
    assert [cuenta["correo"] for cuenta in pagina["datos"]] == [laura.correo]
    clientes = admin.navegador.get("/admin/usuarios", params={"rol": "cliente", "limite": 1}).json()
    assert (len(clientes["datos"]), clientes["total"]) == (1, 2)
