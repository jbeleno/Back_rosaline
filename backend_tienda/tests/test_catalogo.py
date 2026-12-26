from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import Session

from app.catalogo import imagenes
from app.catalogo.modelos import Categoria, Producto

from .datos import Persona, comprar, producto, quedan


def cuerpo(categoria: Categoria, **cambios: object) -> dict[str, object]:
    return {
        "id_categoria": categoria.id_categoria,
        "nombre": "Brownie",
        "descripcion": "Denso y húmedo",
        "precio": "3.25",
    } | cambios


def foto(ancho: int = 800, alto: int = 600, formato: str = "JPEG") -> bytes:
    salida = BytesIO()
    Image.new("RGB", (ancho, alto), "sienna").save(salida, formato)
    return salida.getvalue()


def test_lo_inactivo_no_sale_a_la_venta(
    cliente: TestClient, db: Session, categoria: Categoria, galleta: Producto, torta: Producto
) -> None:
    assert [p["nombre"] for p in cliente.get("/productos").json()] == ["Oreo", "Torta de cumpleaños"]
    galleta.activo = False
    db.commit()
    assert [p["nombre"] for p in cliente.get("/productos").json()] == ["Torta de cumpleaños"]
    assert cliente.get(f"/productos/{galleta.id_producto}").status_code == 404

    categoria.activa = False
    db.commit()
    assert cliente.get("/productos").json() == []
    assert cliente.get("/categorias").json() == []
    assert cliente.get(f"/productos/{torta.id_producto}").status_code == 404


def test_el_precio_sale_como_numero_y_el_catalogo_se_guarda_un_rato(
    cliente: TestClient, galleta: Producto
) -> None:
    respuesta = cliente.get(f"/productos/{galleta.id_producto}")
    assert respuesta.json()["precio"] == 3.5
    assert respuesta.headers["cache-control"].startswith("public, max-age=30")


def test_la_administracion_ve_todo(
    admin: Persona, db: Session, categoria: Categoria, galleta: Producto
) -> None:
    galleta.activo = categoria.activa = False
    db.commit()
    assert admin.navegador.get("/admin/productos").json()["total"] == 1
    assert len(admin.navegador.get("/admin/categorias").json()) == 1
    filtrado = {"buscar": "ore", "id_categoria": categoria.id_categoria}
    assert admin.navegador.get("/admin/productos", params=filtrado).json()["total"] == 1


def test_crear_y_cambiar_un_producto(admin: Persona, categoria: Categoria) -> None:
    creado = admin.navegador.post("/admin/productos", json=cuerpo(categoria, existencias=4))
    assert creado.status_code == 201
    ruta = f"/admin/productos/{creado.json()['id_producto']}"
    cambiado = admin.navegador.put(ruta, json=cuerpo(categoria, precio="4.00", dias_antelacion=1)).json()
    assert (cambiado["precio"], cambiado["dias_antelacion"], cambiado["existencias"]) == (4.0, 1, 4)


@pytest.mark.parametrize(
    "cambios",
    [
        {"precio": "0"},
        {"precio": "1.234"},
        {"precio": "NaN"},
        {"nombre": "  "},
        {"nombre": "x" * 256},
        {"dias_antelacion": 31},
        {"imagen_url": "javascript:alert(1)"},
        {"imagen_url": "https://e.com/" + "x" * 500},
    ],
)
def test_datos_de_producto_que_no_valen(
    admin: Persona, categoria: Categoria, cambios: dict[str, object]
) -> None:
    assert admin.navegador.post("/admin/productos", json=cuerpo(categoria, **cambios)).status_code == 422


def test_un_producto_en_una_categoria_que_no_existe(admin: Persona, categoria: Categoria) -> None:
    assert (
        admin.navegador.post("/admin/productos", json=cuerpo(categoria, id_categoria=99)).status_code == 404
    )


def test_las_existencias_se_suman_no_se_pisan(admin: Persona, galleta: Producto, db: Session) -> None:
    ruta = f"/admin/productos/{galleta.id_producto}/existencias"
    assert admin.navegador.post(ruta, json={"cambio": 10}).json()["existencias"] == 15
    de_mas = admin.navegador.post(ruta, json={"cambio": -16})
    assert (de_mas.status_code, de_mas.json()["detail"]) == (409, "Solo quedan 15")
    assert quedan(db, galleta) == 15


def test_borrar_lo_que_esta_en_uso_es_un_409(
    admin: Persona, cliente: TestClient, db: Session, categoria: Categoria, galleta: Producto
) -> None:
    libre = producto(db, categoria, "Sin ventas", "1.00")
    comprar(cliente, (galleta, 1))
    assert admin.navegador.delete(f"/admin/categorias/{categoria.id_categoria}").status_code == 409
    assert admin.navegador.delete(f"/admin/productos/{galleta.id_producto}").status_code == 409
    assert admin.navegador.delete(f"/admin/productos/{libre.id_producto}").status_code == 204


def test_categorias(admin: Persona) -> None:
    datos = {"nombre": "Saludable", "descripcion_corta": "Sin azúcar añadido", "descripcion_larga": ""}
    creada = admin.navegador.post("/admin/categorias", json=datos).json()
    assert (creada["activa"], creada["descripcion_larga"]) == (True, None)
    ruta = f"/admin/categorias/{creada['id_categoria']}"
    assert admin.navegador.put(ruta, json=datos | {"activa": False}).json()["activa"] is False
    assert admin.navegador.delete(ruta).status_code == 204
    assert admin.navegador.delete(ruta).status_code == 404


def test_subir_una_foto(admin: Persona, cliente: TestClient, galleta: Producto) -> None:
    ruta = f"/admin/productos/{galleta.id_producto}/imagen"
    primera = admin.navegador.put(ruta, files={"foto": foto()}).json()
    assert primera["imagen_anchos"] == [320, 600]
    servida = cliente.get(primera["imagen_url"])
    assert "immutable" in servida.headers["cache-control"]
    imagen = Image.open(BytesIO(servida.content))
    assert (imagen.format, imagen.size) == ("WEBP", (600, 600))
    assert cliente.get(primera["imagen_url"].replace("-600.", "-320.")).status_code == 200

    segunda = admin.navegador.put(ruta, files={"foto": foto(2000, 2000, "PNG")}).json()
    assert segunda["imagen_anchos"] == [320, 640, 960]
    assert cliente.get(primera["imagen_url"]).status_code == 404


CABECERA_CORTA = b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\x04IHDR" + b"\x00" * 8


@pytest.mark.parametrize("contenido", [b"", b"<svg onload=alert(1)>", foto()[:200], CABECERA_CORTA])
def test_lo_que_no_es_una_foto_se_rechaza(admin: Persona, galleta: Producto, contenido: bytes) -> None:
    ruta = f"/admin/productos/{galleta.id_producto}/imagen"
    assert admin.navegador.put(ruta, files={"foto": ("foto.jpg", contenido)}).status_code == 400


def test_una_foto_con_los_metadatos_estropeados_se_rechaza(admin: Persona, galleta: Producto) -> None:
    # Girada, y con una resolución que es un texto: Pillow falla con un TypeError al recolocarla
    girada, resolucion = "0112 0003 00000001 00060000", "011a 0002 00000004 61626300"
    exif = b"Exif\0\0MM" + bytes.fromhex(f"002a 00000008 0002 {girada} {resolucion} 00000000")
    salida = BytesIO()
    Image.new("RGB", (40, 30)).save(salida, "JPEG", exif=exif)
    ruta = f"/admin/productos/{galleta.id_producto}/imagen"
    assert admin.navegador.put(ruta, files={"foto": salida.getvalue()}).status_code == 400


def test_un_texto_en_vez_de_una_foto_se_dice_en_español(admin: Persona, galleta: Producto) -> None:
    ruta = f"/admin/productos/{galleta.id_producto}/imagen"
    respuesta = admin.navegador.put(ruta, data={"foto": "hola"})
    assert (respuesta.status_code, respuesta.json()["errores"][0]["mensaje"]) == (
        422,
        "Este dato no es válido",
    )


def test_una_foto_enorme_se_rechaza(
    admin: Persona, galleta: Producto, monkeypatch: pytest.MonkeyPatch
) -> None:
    ruta = f"/admin/productos/{galleta.id_producto}/imagen"
    monkeypatch.setattr(imagenes, "MAX_PIXELES", 100)
    assert admin.navegador.put(ruta, files={"foto": foto()}).status_code == 400
    monkeypatch.setattr(imagenes, "MAX_BYTES", 10)
    assert "10 MB" in admin.navegador.put(ruta, files={"foto": foto()}).json()["detail"]


def test_una_foto_que_al_abrirla_ocuparia_gigas_se_rechaza(
    admin: Persona, galleta: Producto, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 100)
    ruta = f"/admin/productos/{galleta.id_producto}/imagen"
    assert admin.navegador.put(ruta, files={"foto": foto()}).status_code == 400


def test_una_direccion_con_comodines_no_borra_fotos_de_otros(
    admin: Persona, cliente: TestClient, categoria: Categoria, galleta: Producto, torta: Producto
) -> None:
    ajena = admin.navegador.put(f"/admin/productos/{torta.id_producto}/imagen", files={"foto": foto()}).json()
    ruta = f"/admin/productos/{galleta.id_producto}"
    comodin = {"imagen_url": "/medios/productos/*-1.webp"}
    assert admin.navegador.put(ruta, json=cuerpo(categoria) | comodin).status_code == 200
    admin.navegador.put(ruta, json=cuerpo(categoria) | {"imagen_url": None})
    assert cliente.get(ajena["imagen_url"]).status_code == 200


@pytest.mark.parametrize("como", ["{}", "https://api.rosaline.example{}", "otro ancho"])
def test_borrar_un_producto_no_se_lleva_la_foto_que_otro_enseña(
    admin: Persona, cliente: TestClient, categoria: Categoria, galleta: Producto, torta: Producto, como: str
) -> None:
    foto_ = admin.navegador.put(f"/admin/productos/{torta.id_producto}/imagen", files={"foto": foto()}).json()
    otra = foto_["imagen_url"].replace("-600", "-320")
    misma = cuerpo(categoria) | {
        "imagen_url": otra if como == "otro ancho" else como.format(foto_["imagen_url"])
    }
    admin.navegador.put(f"/admin/productos/{galleta.id_producto}", json=misma)
    assert admin.navegador.delete(f"/admin/productos/{torta.id_producto}").status_code == 204
    assert cliente.get(foto_["imagen_url"]).status_code == 200
    assert admin.navegador.delete(f"/admin/productos/{galleta.id_producto}").status_code == 204
    assert cliente.get(foto_["imagen_url"]).status_code == 404


def test_quitar_la_foto_borra_los_ficheros(
    admin: Persona, cliente: TestClient, categoria: Categoria, galleta: Producto
) -> None:
    ruta = f"/admin/productos/{galleta.id_producto}"
    subida = admin.navegador.put(f"{ruta}/imagen", files={"foto": foto()}).json()
    sigue = admin.navegador.put(ruta, json=cuerpo(categoria)).json()
    assert (sigue["imagen_url"], sigue["imagen_anchos"]) == (subida["imagen_url"], subida["imagen_anchos"])
    sin_foto = admin.navegador.put(ruta, json=cuerpo(categoria) | {"imagen_url": None}).json()
    assert (sin_foto["imagen_url"], sin_foto["imagen_anchos"]) == (None, None)
    assert cliente.get(subida["imagen_url"]).status_code == 404
