"""Las fotos de los productos: cuadradas, en WebP y en varios anchos."""

import logging
import re
from io import BytesIO
from pathlib import Path
from uuid import uuid4

from PIL import Image, ImageOps

from ..nucleo.ajustes import ajustes
from ..nucleo.errores import ErrorDeNegocio

log = logging.getLogger(__name__)

RUTA = "/medios/productos/"
ANCHOS = (320, 640, 960)
CALIDAD = 80
MAX_BYTES = 10 * 1024 * 1024
MAX_PIXELES = 50_000_000
DEMASIADO_GRANDE = "La foto es demasiado grande"
NUESTRA = re.compile(rf"{RUTA}([0-9a-f]{{32}})-\d+\.webp$")


def _carpeta() -> Path:
    carpeta = ajustes().medios_dir / "productos"
    carpeta.mkdir(parents=True, exist_ok=True)
    return carpeta


def _abrir(contenido: bytes) -> Image.Image:
    try:
        imagen = Image.open(BytesIO(contenido), formats=["JPEG", "PNG", "WEBP"])
        if imagen.width * imagen.height > MAX_PIXELES:
            raise ErrorDeNegocio(DEMASIADO_GRANDE)
        return ImageOps.exif_transpose(imagen).convert("RGB")
    except Image.DecompressionBombError as error:
        raise ErrorDeNegocio(DEMASIADO_GRANDE) from error
    except ErrorDeNegocio:
        raise
    except Exception as error:  # Una foto estropeada puede romper Pillow de cualquier manera
        raise ErrorDeNegocio("Sube una foto JPG, PNG o WebP") from error


def guardar(contenido: bytes) -> tuple[str, list[int]]:
    """La dirección de la foto en su mayor tamaño y los anchos en que está. Nunca la amplía."""
    imagen = _abrir(contenido)
    lado = min(imagen.size)
    anchos = sorted({min(ancho, lado) for ancho in ANCHOS})
    nombre, carpeta = uuid4().hex, _carpeta()
    for ancho in anchos:
        recorte = ImageOps.fit(imagen, (ancho, ancho), Image.Resampling.LANCZOS)
        recorte.save(carpeta / f"{nombre}-{ancho}.webp", "WEBP", quality=CALIDAD, method=6)
    return f"{RUTA}{nombre}-{anchos[-1]}.webp", anchos


def nombre_de(url: str | None) -> str | None:
    """El de sus ficheros, si la guardó `guardar`: la dirección también se puede escribir a mano."""
    nuestra = NUESTRA.search(url or "")
    return nuestra[1] if nuestra else None


def borrar(nombre: str) -> None:
    for fichero in _carpeta().glob(f"{nombre}-*.webp"):
        fichero.unlink(missing_ok=True)
