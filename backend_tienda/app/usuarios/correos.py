"""Correos con el PIN de confirmación y el de recuperación."""

from ..nucleo import correo

PIE = "© 2025 Rosaline Bakery. Todos los derechos reservados."

PLANTILLA = """\
<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8">
  <style>
    body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
    .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
    .header {{ background-color: #d4a574; color: white; padding: 20px; text-align: center; }}
    .content {{ padding: 20px; background-color: #f9f9f9; }}
    .pin-box {{ background-color: #fff; border: 2px solid #d4a574; border-radius: 8px; padding: 20px;
                text-align: center; margin: 20px 0; }}
    .pin {{ font-size: 32px; font-weight: bold; color: #d4a574; letter-spacing: 8px;
            font-family: 'Courier New', monospace; }}
    .footer {{ text-align: center; padding: 20px; color: #666; font-size: 12px; }}
    .warning {{ background-color: #fff3cd; border-left: 4px solid #ffc107; padding: 10px; margin: 15px 0; }}
  </style>
</head>
<body>
  <div class="container">
    <div class="header"><h1>{titulo}</h1></div>
    <div class="content">
      <h2>{saludo}</h2>
      <p>{motivo}</p>
      <div class="pin-box"><div class="pin">{pin}</div></div>
      <div class="warning"><strong>⚠️ Importante:</strong> {aviso}</div>
      {instrucciones}
    </div>
    <div class="footer">{pie}</div>
  </div>
</body>
</html>
"""


def _enviar_pin(
    destinatario: str,
    asunto: str,
    pin: str,
    *,
    titulo: str,
    saludo: str,
    motivo: str,
    aviso: str,
    instrucciones: list[str],
    pie: list[str],
) -> bool:
    html = PLANTILLA.format(
        titulo=titulo,
        saludo=saludo,
        motivo=motivo,
        pin=pin,
        aviso=aviso,
        instrucciones="\n      ".join(f"<p>{linea}</p>" for linea in instrucciones),
        pie="".join(f"<p>{linea}</p>" for linea in pie),
    )
    texto = "\n\n".join([saludo, motivo, f"PIN: {pin}", aviso, *instrucciones, *pie])
    return correo.enviar(destinatario, asunto, texto, html)


def enviar_confirmacion(destinatario: str, nombre: str, pin: str) -> bool:
    return _enviar_pin(
        destinatario,
        "Confirma tu cuenta - Rosaline Bakery",
        pin,
        titulo="🍪 Rosaline Bakery",
        saludo=f"¡Bienvenido, {nombre}!",
        motivo="Gracias por registrarte en Rosaline Bakery. Para completar tu registro, ingresa el siguiente "
        "PIN de confirmación en la página de registro:",
        aviso="Este PIN expirará en 15 minutos. Si no lo usas a tiempo, puedes solicitar uno nuevo.",
        instrucciones=[
            "Ingresa este PIN en la página donde te registraste para confirmar tu cuenta.",
            "Si no creaste esta cuenta, puedes ignorar este correo.",
        ],
        pie=[PIE],
    )


def enviar_recuperacion(destinatario: str, nombre: str, pin: str) -> bool:
    return _enviar_pin(
        destinatario,
        "Recuperación de contraseña - Rosaline Bakery",
        pin,
        titulo="🔐 Recuperación de Contraseña",
        saludo=f"Hola, {nombre}",
        motivo="Recibimos una solicitud para restablecer la contraseña de tu cuenta. "
        "Usa el siguiente PIN para continuar:",
        aviso="Este PIN expirará en 15 minutos. Si no solicitaste este cambio, ignora este correo.",
        instrucciones=["Ingresa este PIN en la página de recuperación de contraseña para continuar."],
        pie=[PIE, "Por seguridad, nunca compartas este PIN con nadie."],
    )
