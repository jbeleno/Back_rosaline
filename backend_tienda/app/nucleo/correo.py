"""Envío de correo por SMTP."""

import logging
import smtplib
from email.message import EmailMessage

from .ajustes import ajustes

log = logging.getLogger(__name__)


def enviar(destinatario: str, asunto: str, texto: str, html: str) -> bool:
    """True si el servidor lo aceptó. Un fallo se registra: no debe tumbar la operación que lo pide."""
    conf = ajustes()
    if not conf.smtp_user or not conf.smtp_password:
        log.warning("SMTP sin configurar: no se envía «%s»", asunto)
        return False

    mensaje = EmailMessage()
    mensaje["Subject"] = asunto
    mensaje["From"] = f"{conf.smtp_from_name} <{conf.smtp_from_email or conf.smtp_user}>"
    mensaje["To"] = destinatario
    mensaje.set_content(texto)
    mensaje.add_alternative(html, subtype="html")

    try:
        with smtplib.SMTP(conf.smtp_host, conf.smtp_port) as servidor:
            servidor.starttls()
            servidor.login(conf.smtp_user, conf.smtp_password.get_secret_value())
            servidor.send_message(mensaje)
    except (OSError, smtplib.SMTPException):
        log.exception("No se pudo enviar «%s»", asunto)
        return False
    return True
