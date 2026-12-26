"""Lo que pasa cuando dos personas hacen algo a la vez, sobre PostgreSQL de verdad."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from time import monotonic, sleep
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.catalogo.modelos import Categoria, Producto
from app.clientes.modelos import Cliente
from app.nucleo.ajustes import ajustes
from app.nucleo.base_datos import SessionLocal
from app.nucleo.reloj import hoy_en_la_tienda
from app.pagos.pasarela import PasarelaNoDisponible
from app.pagos.paypal import PayPal
from app.pedidos.liberador import liberar_vencidas
from app.pedidos.modelos import Pedido
from app.usuarios.modelos import Rol, Usuario

from .datos import Persona, compra, persona, producto, quedan
from .paypal_falso import PayPalFalso
from .test_pago import por_pagar
from .test_reservas import vencer


def a_la_vez[T](*tareas: Callable[[], T]) -> list[T]:
    salida = Barrier(len(tareas))

    def esperar(tarea: Callable[[], T]) -> T:
        salida.wait()
        return tarea()

    with ThreadPoolExecutor(len(tareas)) as hilos:
        return list(hilos.map(esperar, tareas))


@pytest.mark.parametrize("ronda", range(10))
def test_la_ultima_unidad_solo_se_vende_una_vez(
    cliente: TestClient, db: Session, categoria: Categoria, ronda: int
) -> None:
    ultima = producto(db, categoria, "La última", "3.50", existencias=1)
    cuerpos = [compra(cliente, (ultima, 1), correo=f"c{n}@ejemplo.com") for n in range(2)]
    codigos = a_la_vez(*(lambda c=c: cliente.post("/pedidos", json=c).status_code for c in cuerpos))
    assert sorted(codigos) == [201, 409]
    assert quedan(db, ultima) == 0


@pytest.mark.parametrize("ronda", range(5))
def test_un_doble_clic_sobre_la_ultima_unidad_no_dice_que_se_agoto(
    cliente: TestClient, db: Session, categoria: Categoria, ronda: int
) -> None:
    cuerpo = compra(cliente, (producto(db, categoria, "La última", "3.50", existencias=1), 1))
    codigos = a_la_vez(*[lambda: cliente.post("/pedidos", json=cuerpo).status_code] * 2)
    assert codigos == [201, 201]


def test_el_tope_de_pedidos_sin_pagar_no_se_salta_en_paralelo(cliente: TestClient, galleta: Producto) -> None:
    cuerpos = [compra(cliente, (galleta, 1)) for _ in range(5)]
    codigos = a_la_vez(*(lambda c=c: cliente.post("/pedidos", json=c).status_code for c in cuerpos))
    assert sorted(codigos) == [201, 201, 201, 400, 400]


def test_comprar_mientras_se_guarda_el_carrito(
    db: Session, categoria: Categoria, laura: Persona, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ajustes(), "cupo_por_franja", 100)
    productos = [producto(db, categoria, f"Producto {n}", "1.00", existencias=99) for n in range(12)]
    lineas = [{"id_producto": p.id_producto, "cantidad": 1} for p in productos]
    for ronda in range(12):
        cuerpo = compra(laura.navegador, *((p, 1) for p in productos))

        def guardar(espera: float = ronda / 2000) -> int:
            sleep(espera)
            return laura.navegador.put("/carrito", json=lineas).status_code

        comprar_ = lambda c=cuerpo: laura.navegador.post("/pedidos", json=c)  # noqa: E731
        hecho, guardado = a_la_vez(comprar_, guardar)
        assert (hecho.status_code, guardado) == (201, 200)
        laura.navegador.post(f"/pedidos/{hecho.json()['codigo']}/cancelar")


def test_dos_pestañas_guardando_el_carrito_a_la_vez(laura: Persona, galleta: Producto) -> None:
    lineas = [{"id_producto": galleta.id_producto, "cantidad": 2}]
    for _ in range(5):
        laura.navegador.put("/carrito", json=[])
        guardar = lambda: laura.navegador.put("/carrito", json=lineas).status_code  # noqa: E731
        assert a_la_vez(*[guardar] * 4) == [200] * 4


def test_dos_direcciones_principales_a_la_vez(laura: Persona) -> None:
    cuerpo = {"direccion": "Calle 1 # 2-3", "principal": True}
    for _ in range(3):
        guardar = lambda: laura.navegador.post("/perfil/direcciones", json=cuerpo).status_code  # noqa: E731
        assert a_la_vez(*[guardar] * 3) == [201] * 3
    guardadas = laura.navegador.get("/perfil").json()["cliente"]["direcciones"]
    assert [direccion["principal"] for direccion in guardadas] == [True] + [False] * 8


def test_dos_carritos_con_los_mismos_productos_en_otro_orden_no_se_bloquean(
    cliente: TestClient, db: Session, categoria: Categoria
) -> None:
    uno, dos = (producto(db, categoria, nombre, "1.00", existencias=20) for nombre in ("Uno", "Dos"))
    cuerpos = [
        compra(cliente, *lineas, correo=f"c{n}@ejemplo.com")
        for n, lineas in enumerate([((uno, 1), (dos, 1)), ((dos, 1), (uno, 1))] * 4)
    ]
    codigos = a_la_vez(*(lambda c=c: cliente.post("/pedidos", json=c).status_code for c in cuerpos))
    assert codigos == [201] * 8
    assert (quedan(db, uno), quedan(db, dos)) == (12, 12)


def test_un_doble_clic_crea_un_solo_pedido(cliente: TestClient, galleta: Producto, db: Session) -> None:
    cuerpo = compra(cliente, (galleta, 1))
    respuestas = a_la_vez(*[lambda: cliente.post("/pedidos", json=cuerpo)] * 4)
    assert {r.status_code for r in respuestas} == {201}
    assert len({r.json()["codigo"] for r in respuestas}) == 1
    assert quedan(db, galleta) == 4


def test_el_ultimo_hueco_de_una_franja(
    cliente: TestClient, db: Session, categoria: Categoria, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ajustes(), "cupo_por_franja", 1)
    productos = [producto(db, categoria, f"Producto {n}", "1.00", existencias=5) for n in range(3)]
    base = compra(cliente, (productos[0], 1))
    cuerpos = [
        base
        | {
            "clave": str(uuid4()),
            "correo": f"c{p.id_producto}@ejemplo.com",
            "lineas": [{"id_producto": p.id_producto, "cantidad": 1}],
        }
        for p in productos
    ]
    codigos = a_la_vez(*(lambda c=c: cliente.post("/pedidos", json=c).status_code for c in cuerpos))
    assert sorted(codigos) == [201, 409, 409]


def test_dos_capturas_a_la_vez_cobran_una_vez(
    cliente: TestClient, galleta: Producto, paypal: PayPalFalso
) -> None:
    codigo = por_pagar(cliente, (galleta, 1))
    paypal.tarda = 0.2
    captura = f"/pedidos/{codigo}/paypal/captura"
    respuestas = a_la_vez(*[lambda: cliente.post(captura)] * 3)
    assert sorted(r.json().get("motivo", "cobrado") for r in respuestas) == [
        "cobrado",
        "en_curso",
        "en_curso",
    ]
    assert cliente.post(captura).json()["pagado"] is True
    assert paypal.capturas_hechas == 1


def test_un_cobro_lento_repetido_no_deja_la_tienda_sin_conexiones(
    cliente: TestClient, galleta: Producto, paypal: PayPalFalso
) -> None:
    codigo = por_pagar(cliente, (galleta, 1))
    paypal.tarda = 1.0

    def catalogo() -> float:
        sleep(0.3)
        antes = monotonic()
        assert cliente.get("/productos").status_code == 200
        return monotonic() - antes

    capturas = [lambda: float(cliente.post(f"/pedidos/{codigo}/paypal/captura").status_code)] * 30
    assert a_la_vez(*capturas, catalogo)[-1] < 0.5


def test_pagar_y_cancelar_tienen_un_tope_por_red(cliente: TestClient) -> None:
    codigos = {cliente.post("/pedidos/NOEXISTE/paypal/captura").status_code for _ in range(60)}
    assert codigos == {404}
    for ruta in ("paypal", "paypal/captura", "cancelar"):
        assert cliente.post(f"/pedidos/NOEXISTE/{ruta}").status_code == 429


def test_dos_registros_a_la_vez_con_el_mismo_correo(cliente: TestClient, db: Session) -> None:
    for ronda in range(5):
        cuerpo = {"correo": f"nueva{ronda}@ejemplo.com", "nombre": "Nueva", "apellido": "Prueba"}
        registrar = lambda c=cuerpo: cliente.post("/registro", json=c).status_code  # noqa: E731
        assert a_la_vez(*[registrar] * 3) == [202] * 3


def test_cerrar_el_mismo_dia_a_la_vez(admin: Persona) -> None:
    for ronda in range(5):
        ruta = f"/admin/cierres/{hoy_en_la_tienda() + timedelta(days=3 + ronda)}"
        cerrar = lambda r=ruta: admin.navegador.put(r, json={"motivo": "Feria"}).status_code  # noqa: E731
        assert a_la_vez(*[cerrar] * 4) == [200] * 4


def test_el_liberador_no_suelta_un_pedido_que_se_esta_cobrando(
    cliente: TestClient, galleta: Producto, db: Session, paypal: PayPalFalso
) -> None:
    codigo = por_pagar(cliente, (galleta, 1))
    vencer(db, codigo)
    paypal.tarda = 0.3

    def liberar() -> int:
        with SessionLocal() as otra:
            return sum(liberar_vencidas(otra) for _ in range(20))

    a_la_vez(lambda: cliente.post(f"/pedidos/{codigo}/paypal/captura"), liberar)
    pedido = cliente.get(f"/pedidos/{codigo}").json()
    # Gane quien gane, el dinero y las existencias cuentan lo mismo
    if pedido["estado"] == "confirmado":
        assert (paypal.capturas_hechas, quedan(db, galleta)) == (1, 4)
    else:
        assert (paypal.capturas_hechas, quedan(db, galleta)) == (0, 5)


def test_dos_cancelaciones_a_la_vez_devuelven_una_vez(
    cliente: TestClient, galleta: Producto, db: Session, paypal: PayPalFalso
) -> None:
    codigo = por_pagar(cliente, (galleta, 2))
    a_la_vez(*[lambda: cliente.post(f"/pedidos/{codigo}/cancelar")] * 4)
    assert quedan(db, galleta) == 5


def test_los_intentos_en_paralelo_no_se_saltan_el_limite(cliente: TestClient, laura: Persona) -> None:
    cuerpo = {"correo": laura.correo, "contraseña": "mala"}
    codigos = a_la_vez(*[lambda: cliente.post("/login", json=cuerpo).status_code] * 12)
    assert codigos.count(401) == 5


def test_estrenar_el_perfil_varias_veces_a_la_vez(laura: Persona, db: Session) -> None:
    datos = {"nombre": "Laura", "apellido": "Prueba", "telefono": "300 123 4567"}
    for _ in range(5):
        db.execute(delete(Cliente))
        db.commit()
        assert a_la_vez(*[lambda: laura.navegador.put("/perfil", json=datos).status_code] * 6) == [200] * 6


def test_cerrar_y_abrir_el_mismo_dia_a_la_vez(admin: Persona) -> None:
    ruta = f"/admin/cierres/{hoy_en_la_tienda()}"
    cerrar = lambda: admin.navegador.put(ruta, json={"motivo": "Inventario"}).status_code  # noqa: E731
    abrir = lambda: admin.navegador.delete(ruta).status_code  # noqa: E731
    for _ in range(15):
        codigos = a_la_vez(*[cerrar, abrir] * 3)
        assert set(codigos) == {200, 204}


@pytest.mark.parametrize("accion", ["paypal", "paypal/captura", "cancelar"])
def test_con_el_pedido_ocupado_no_se_espera_a_nadie(
    cliente: TestClient, galleta: Producto, paypal: PayPalFalso, accion: str
) -> None:
    codigo = por_pagar(cliente, (galleta, 1))
    with SessionLocal() as otra:
        otra.execute(select(Pedido).where(Pedido.codigo == codigo).with_for_update())
        ocupado = cliente.post(f"/pedidos/{codigo}/{accion}")
    assert (ocupado.status_code, ocupado.json()["motivo"]) == (409, "en_curso")


def test_si_paypal_no_contesta_no_se_hace_cola_para_comprobarlo(paypal: PayPalFalso) -> None:
    cuenta = PayPal()
    paypal.caido, paypal.tarda = True, 0.3

    def consultar() -> str:
        try:
            return cuenta.consultar("ORDEN1").situacion
        except PasarelaNoDisponible:
            return "no disponible"

    assert a_la_vez(*[consultar] * 5) == ["no disponible"] * 5
    assert paypal.peticiones == ["POST /v1/oauth2/token"]
    paypal.caido = False
    assert consultar() == "no_existe"


@pytest.mark.parametrize("ronda", range(5))
@pytest.mark.parametrize(("quitar", "hecho"), [("rol", 200), ("cuenta", 204)])
def test_dos_super_admin_no_se_quitan_a_la_vez(db: Session, quitar: str, hecho: int, ronda: int) -> None:
    una, otra = (persona(db, f"super{n}@ejemplo.com", rol="super_admin") for n in range(2))

    def quitarle(quien: Persona, a: Persona) -> int:
        ruta = f"/admin/usuarios/{a.id_usuario}"
        if quitar == "cuenta":
            return quien.navegador.delete(ruta).status_code
        return quien.navegador.put(f"{ruta}/rol", json={"rol": "cliente"}).status_code

    codigos = a_la_vez(lambda: quitarle(una, otra), lambda: quitarle(otra, una))
    assert sorted(codigos) == [hecho, 403]
    assert db.scalar(select(func.count()).where(Usuario.rol == Rol.super_admin)) == 1
