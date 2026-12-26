"""Los fallos de validación, dichos a quien rellena el formulario."""

from collections.abc import Mapping
from typing import Any

NO_VALE = "Este dato no es válido"
MENSAJES = {
    "missing": "Falta este dato",
    "string_too_long": "Como mucho, {max_length} caracteres",
    "string_pattern_mismatch": "Tiene algo que no se admite",
    "greater_than_equal": "Como mínimo, {ge}",
    "less_than_equal": "Como máximo, {le}",
    "greater_than": "Tiene que ser más de {gt}",
    "too_short": "Falta algún elemento",
    "too_long": "Como mucho, {max_length} elementos",
    "decimal_max_places": "Como mucho, {decimal_places} decimales",
}


class DatoIncorrecto(ValueError):
    """El de un esquema de la tienda: ya está escrito para quien rellena el formulario."""


def en_palabras(fallo: Mapping[str, Any]) -> str:
    contexto = fallo.get("ctx", {})
    if fallo["type"] == "string_too_short":
        minimo = contexto["min_length"]
        return f"Al menos, {minimo} caracteres" if minimo > 1 else MENSAJES["missing"]
    if fallo["type"] == "value_error":
        propio = contexto.get("error")
        if isinstance(propio, DatoIncorrecto):
            return str(propio)
        return NO_VALE if propio else "Ese correo no es válido"
    return MENSAJES.get(fallo["type"], NO_VALE).format(**contexto)
