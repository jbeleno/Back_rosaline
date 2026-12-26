"""El correo que lleva el PIN."""

from ..nucleo import correo


def enviar_pin(destinatario: str, pin: str, *, cuenta_nueva: bool) -> None:
    if cuenta_nueva:
        asunto, motivo = "Tu código para crear la cuenta", "Escríbelo en la tienda para terminar tu registro."
    else:
        asunto = "Tu código para entrar"
        motivo = "Escríbelo en la tienda para elegir una contraseña nueva y entrar en tu cuenta."
    correo.enviar(
        destinatario,
        asunto,
        [
            motivo,
            "Caduca en 15 minutos.",
            "Si no lo has pedido, ignora este correo: nadie puede usarlo sin ti.",
        ],
        destacado=pin,
    )
