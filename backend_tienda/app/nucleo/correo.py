"""Envío de correo por SMTP."""

import logging
import smtplib
from email.message import EmailMessage
from html import escape

from .ajustes import ajustes

log = logging.getLogger(__name__)

SEGUNDOS = 15
PIE = "Rosaline Bakery · Calle 50 # 3W-45, Neiva"
PLANTILLA = """\
<!DOCTYPE html>
<html lang="es"><head><meta charset="UTF-8"></head>
<body style="margin:0;background:#f6f0fa;font-family:Arial,sans-serif;line-height:1.6;color:#33203f">
<div style="max-width:560px;margin:0 auto;padding:32px 24px;background:#fff">
<p style="font-size:20px;font-weight:bold;color:#5a2a6e;margin:0 0 24px">Rosaline Bakery</p>
{parrafos}
<p style="font-size:12px;color:#6f5f78;margin:32px 0 0">{pie}</p>
</div></body></html>
"""


def enviar(destinatario: str, asunto: str, parrafos: list[str], destacado: str | None = None) -> bool:
    """True si el servidor lo aceptó. Un fallo se registra: no debe tumbar la operación que lo pide."""
    conf = ajustes()
    if not conf.smtp_user or not conf.smtp_password:
        if conf.environment == "development":
            log.warning("Correo sin enviar a %s: %s | %s | %s", destinatario, asunto, destacado, parrafos)
        else:
            log.error("SMTP sin configurar: no se envía «%s»", asunto)
        return False

    mensaje = EmailMessage()
    mensaje["Subject"] = asunto
    mensaje["From"] = f"{conf.smtp_from_name} <{conf.smtp_from_email or conf.smtp_user}>"
    mensaje["To"] = destinatario
    mensaje.set_content("\n\n".join([*([destacado] if destacado else []), *parrafos, PIE]))
    mensaje.add_alternative(_html(parrafos, destacado), subtype="html")

    try:
        with smtplib.SMTP(conf.smtp_host, conf.smtp_port, timeout=SEGUNDOS) as servidor:
            servidor.starttls()
            servidor.login(conf.smtp_user, conf.smtp_password.get_secret_value())
            servidor.send_message(mensaje)
    except (OSError, smtplib.SMTPException):
        log.exception("No se pudo enviar «%s»", asunto)
        return False
    return True


def _html(parrafos: list[str], destacado: str | None) -> str:
    trozos = [f"<p>{escape(parrafo)}</p>" for parrafo in parrafos]
    if destacado:
        estilo = "font-size:28px;font-weight:bold;letter-spacing:4px;color:#5a2a6e;margin:0 0 16px"
        trozos.insert(0, f'<p style="{estilo}">{escape(destacado)}</p>')
    return PLANTILLA.format(parrafos="\n".join(trozos), pie=escape(PIE))
