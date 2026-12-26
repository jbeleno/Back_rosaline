from app.catalogo.modelos import Producto

from .datos import Persona, comprar


def lineas(*pares: tuple[Producto | int, int]) -> list[dict[str, int]]:
    return [{"id_producto": p if isinstance(p, int) else p.id_producto, "cantidad": c} for p, c in pares]


def test_se_guarda_entero_y_cada_cuenta_tiene_el_suyo(
    laura: Persona, otra: Persona, galleta: Producto, torta: Producto
) -> None:
    api = laura.navegador
    assert api.put("/carrito", json=lineas((galleta, 2), (torta, 1))).json() == lineas(
        (galleta, 2), (torta, 1)
    )
    assert api.put("/carrito", json=lineas((galleta, 3))).json() == lineas((galleta, 3))
    assert api.get("/carrito").json() == lineas((galleta, 3))
    assert otra.navegador.get("/carrito").json() == []


def test_un_producto_que_ya_no_existe_se_cae_sin_romper(laura: Persona, galleta: Producto) -> None:
    assert laura.navegador.put("/carrito", json=lineas((galleta, 1), (999, 1))).json() == lineas((galleta, 1))


def test_cantidades_que_no_valen(laura: Persona, galleta: Producto) -> None:
    for cantidad in (0, -1, 101):
        assert laura.navegador.put("/carrito", json=lineas((galleta, cantidad))).status_code == 422


def test_comprar_vacia_el_carrito(laura: Persona, galleta: Producto) -> None:
    laura.navegador.put("/carrito", json=lineas((galleta, 1)))
    comprar(laura.navegador, (galleta, 1))
    assert laura.navegador.get("/carrito").json() == []
