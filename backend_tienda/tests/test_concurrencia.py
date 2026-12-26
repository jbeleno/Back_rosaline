"""Lo que pasa cuando dos personas hacen algo a la vez, sobre PostgreSQL de verdad."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from time import sleep
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.catalogo.modelos import Categoria, Producto
from app.nucleo.ajustes import ajustes
from app.nucleo.base_datos import SessionLocal
from app.pedidos.liberador import liberar_vencidas

from .datos import Persona, compra, producto, quedan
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
    respuestas = a_la_vez(*[lambda: cliente.post(f"/pedidos/{codigo}/paypal/captura")] * 3)
    assert [r.json()["pagado"] for r in respuestas] == [True] * 3
    assert paypal.capturas_hechas == 1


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
