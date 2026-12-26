"""Días y franjas en que se puede entregar."""

from datetime import date, datetime, time, timedelta

import pytest
from fastapi.testclient import TestClient

from app.agenda.calendario import dias_abiertos
from app.catalogo.modelos import Producto
from app.nucleo.ajustes import ajustes

from .datos import Persona, compra, comprar

ZONA = ajustes().zona
MIERCOLES = datetime(2030, 1, 2, 9, 0, tzinfo=ZONA)


def dias(ahora: datetime = MIERCOLES, antelacion: int = 0, cierres=(), ocupacion=None):
    return dias_abiertos(ahora, antelacion, cierres, ocupacion or {})


def test_los_domingos_y_los_cierres_no_salen() -> None:
    fechas = [dia.fecha for dia in dias(cierres={date(2030, 1, 3)})]
    assert fechas[:4] == [date(2030, 1, dia) for dia in (2, 4, 5, 7)]
    assert fechas[-1] == date(2030, 2, 1)


def test_la_antelacion_salta_dias() -> None:
    assert dias(antelacion=2)[0].fecha == date(2030, 1, 4)


@pytest.mark.parametrize(
    ("hora", "franjas"),
    [(time(9), [8, 11, 15]), (time(10), [8, 11, 15]), (time(10, 1), [11, 15]), (time(17, 59), [15])],
)
def test_hoy_solo_quedan_las_franjas_que_dan_tiempo(hora: time, franjas: list[int]) -> None:
    hoy = dias(datetime.combine(MIERCOLES.date(), hora, ZONA))[0]
    assert (hoy.fecha, [franja.desde.hour for franja in hoy.franjas]) == (MIERCOLES.date(), franjas)


def test_cuando_ya_no_da_tiempo_hoy_no_sale() -> None:
    assert dias(MIERCOLES.replace(hour=18, minute=1))[0].fecha == date(2030, 1, 3)


def test_una_franja_llena_sale_como_no_disponible() -> None:
    cupo = ajustes().cupo_por_franja
    hoy = dias(ocupacion={(MIERCOLES.date(), time(8)): cupo, (MIERCOLES.date(), time(11)): cupo - 1})[0]
    assert [franja.disponible for franja in hoy.franjas] == [False, True, True]


def test_el_cupo_se_respeta_al_comprar_y_cancelar_lo_libera(
    cliente: TestClient, galleta: Producto, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ajustes(), "cupo_por_franja", 1)
    cuerpo = compra(cliente, (galleta, 1))
    codigo = cliente.post("/pedidos", json=cuerpo).json()["codigo"]
    otro = compra(cliente, (galleta, 1)) | {k: cuerpo[k] for k in ("entrega_fecha", "entrega_desde")}
    lleno = cliente.post("/pedidos", json=otro)
    assert (lleno.status_code, lleno.json()["motivo"]) == (409, "entrega")
    cliente.post(f"/pedidos/{codigo}/cancelar")
    assert cliente.post("/pedidos", json=otro).status_code == 201


def test_no_se_admite_una_fecha_dentro_de_la_antelacion(cliente: TestClient, torta: Producto) -> None:
    manana = cliente.get("/entregas").json()[0]
    cuerpo = compra(cliente, (torta, 1), entrega_fecha=manana["fecha"])
    if date.fromisoformat(cuerpo["entrega_fecha"]) >= date.today() + timedelta(days=2):  # noqa: DTZ011
        pytest.skip("hoy y mañana está cerrado")
    assert cliente.post("/pedidos", json=cuerpo).status_code == 409


@pytest.mark.parametrize("cambios", [{"entrega_fecha": "2000-01-03"}, {"entrega_desde": "03:00"}])
def test_una_fecha_o_una_hora_inventadas(
    cliente: TestClient, galleta: Producto, cambios: dict[str, str]
) -> None:
    assert cliente.post("/pedidos", json=compra(cliente, (galleta, 1), **cambios)).status_code == 409


def test_cerrar_un_dia(admin: Persona, cliente: TestClient, galleta: Producto) -> None:
    cuerpo = compra(cliente, (galleta, 1))
    ruta = f"/admin/cierres/{cuerpo['entrega_fecha']}"
    assert admin.navegador.put(ruta, json={"motivo": "Inventario"}).json()["motivo"] == "Inventario"
    assert cuerpo["entrega_fecha"] not in [dia["fecha"] for dia in cliente.get("/entregas").json()]
    assert cliente.post("/pedidos", json=cuerpo).status_code == 409
    assert len(admin.navegador.get("/admin/cierres").json()) == 1

    assert admin.navegador.delete(ruta).status_code == 204
    assert cliente.post("/pedidos", json=cuerpo).status_code == 201


def test_la_antelacion_del_pedido_es_la_del_producto_que_mas_pide(
    cliente: TestClient, galleta: Producto, torta: Producto
) -> None:
    primera = cliente.get("/entregas", params={"dias_antelacion": 2}).json()[0]["fecha"]
    assert comprar(cliente, (galleta, 1), (torta, 1))["entrega_fecha"] >= primera
