"""Errores de negocio: la lógica los lanza y `respuestas` los traduce a HTTP."""


class ErrorDeNegocio(Exception):
    """La petición es válida, pero las reglas de la tienda no la permiten."""

    estado = 400

    def __init__(self, detalle: str):
        super().__init__(detalle)
        self.detalle = detalle


class SinPermiso(ErrorDeNegocio):
    estado = 403


class NoEncontrado(ErrorDeNegocio):
    estado = 404


class Conflicto(ErrorDeNegocio):
    estado = 409


class DemasiadosIntentos(ErrorDeNegocio):
    estado = 429

    def __init__(self) -> None:
        super().__init__("Demasiados intentos. Vuelve a probar más tarde.")
