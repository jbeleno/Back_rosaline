"""Registro, acceso, confirmación de la cuenta y contraseña."""

from typing import Annotated, Any

from fastapi import APIRouter, Body, HTTPException, status

from ..nucleo.base_datos import Sesion
from . import correos, cuentas, modelos, tokens
from .esquemas import Usuario, UsuarioCreate
from .esquemas_sesion import (
    CambiarContraseñaRequest,
    CambiarContraseñaResponse,
    ConfirmarCuentaRequest,
    ConfirmarCuentaResponse,
    ReenviarConfirmacionRequest,
    ReenviarConfirmacionResponse,
    SolicitarRecuperacionRequest,
    SolicitarRecuperacionResponse,
    ValidarPinRequest,
    ValidarPinResponse,
)

rutas = APIRouter(tags=["Autenticación"])

SIN_CONFIRMAR = (
    "Debes confirmar tu cuenta antes de iniciar sesión. "
    "Revisa tu correo para obtener el PIN de confirmación o solicita uno nuevo."
)


def _ejemplo(descripcion: str, cuerpo: dict[str, str]) -> dict[str, Any]:
    return {"description": descripcion, "content": {"application/json": {"example": cuerpo}}}


@rutas.post(
    "/usuarios/",
    summary="Registrar nuevo usuario",
    status_code=status.HTTP_201_CREATED,
    response_model=Usuario,
    responses={
        201: {"description": "Usuario creado exitosamente"},
        400: {"description": "El correo ya está registrado"},
        422: {"description": "Error de validación"},
    },
)
def crear_usuario(usuario: UsuarioCreate, db: Sesion) -> modelos.Usuario:
    """
    Crea un nuevo usuario y envía email de confirmación con PIN.

    **Importante**: Después de registrarte, recibirás un PIN de 6 dígitos por email.
    Ingresa este PIN en la misma página de registro para confirmar tu cuenta.

    El usuario se crea con rol "cliente" por defecto.
    """
    nuevo, pin = cuentas.registrar(db, usuario.correo, usuario.contraseña)
    correos.enviar_confirmacion(nuevo.correo, nuevo.nombre, pin)
    return nuevo


@rutas.post(
    "/login",
    summary="Iniciar sesión",
    response_description="Token JWT de acceso",
    responses={
        200: _ejemplo(
            "Login exitoso",
            {"access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...", "token_type": "bearer"},
        ),
        401: _ejemplo("Credenciales incorrectas", {"detail": "Credenciales incorrectas"}),
        403: _ejemplo("Cuenta no confirmada", {"detail": SIN_CONFIRMAR}),
        422: _ejemplo("Error de validación", {"detail": "Se requieren correo y contraseña"}),
    },
)
def login(
    db: Sesion,
    datos: Annotated[
        dict[str, Any], Body(examples=[{"correo": "usuario@ejemplo.com", "contraseña": "miPassword123"}])
    ],
) -> Any:
    """
    Inicia sesión con correo y contraseña.

    Retorna un token JWT que debe ser usado en el header `Authorization: Bearer <token>`
    para acceder a los endpoints protegidos.

    **El token expira en 60 minutos por defecto.**

    **Importante**: La cuenta debe estar confirmada antes de poder iniciar sesión.
    Si no has confirmado tu cuenta, recibirás un error 403. Puedes solicitar un nuevo
    PIN de confirmación usando `/usuarios/reenviar-confirmacion`.

    El token incluye:
    - `sub`: Correo del usuario
    - `id_usuario`: ID del usuario
    - `rol`: Rol del usuario (cliente, admin o super_admin)
    """
    correo, contraseña = datos.get("correo"), datos.get("contraseña")
    if not correo or not contraseña:
        raise HTTPException(422, "Se requieren correo y contraseña")
    usuario = cuentas.entrar(db, correo, contraseña)
    if usuario is None:
        raise HTTPException(401, "Credenciales incorrectas")
    if not usuario.verificado:
        raise HTTPException(403, SIN_CONFIRMAR)
    return {
        "access_token": tokens.emitir(usuario.id_usuario, usuario.correo, usuario.rol),
        "token_type": "bearer",
    }


@rutas.post(
    "/usuarios/confirmar-cuenta",
    summary="Confirmar cuenta con PIN",
    response_model=ConfirmarCuentaResponse,
    responses={
        200: {"description": "Cuenta confirmada exitosamente"},
        400: {"description": "PIN inválido o expirado"},
        404: {"description": "Usuario no encontrado"},
    },
)
def confirmar_cuenta(request: ConfirmarCuentaRequest, db: Sesion) -> ConfirmarCuentaResponse:
    """
    Confirma la cuenta de un usuario usando el correo y PIN recibido por email.

    Este endpoint debe ser llamado después del registro para activar la cuenta.
    El usuario debe ingresar el PIN de 6 dígitos que recibió en su correo electrónico.

    **Flujo**:
    1. Usuario se registra en `/usuarios/`
    2. Recibe un PIN de 6 dígitos por email
    3. Ingresa el PIN en la misma página de registro
    4. Frontend llama a este endpoint con correo + PIN
    5. Cuenta confirmada, usuario puede hacer login
    """
    cuentas.confirmar(db, request.correo, request.pin)
    return ConfirmarCuentaResponse(mensaje="Cuenta confirmada exitosamente", email_verificado=True)


@rutas.post(
    "/usuarios/reenviar-confirmacion",
    summary="Reenviar PIN de confirmación",
    response_model=ReenviarConfirmacionResponse,
)
def reenviar_confirmacion(request: ReenviarConfirmacionRequest, db: Sesion) -> ReenviarConfirmacionResponse:
    """
    Reenvía el email de confirmación con un nuevo PIN.

    Útil si no recibiste el email inicial o el PIN expiró.
    El nuevo PIN expirará en 15 minutos.
    """
    usuario, pin = cuentas.renovar_confirmacion(db, request.correo)
    correos.enviar_confirmacion(usuario.correo, usuario.nombre, pin)
    return ReenviarConfirmacionResponse(
        mensaje="PIN de confirmación reenviado. Revisa tu bandeja de entrada."
    )


@rutas.post(
    "/usuarios/solicitar-recuperacion",
    summary="Solicitar recuperación de contraseña",
    response_model=SolicitarRecuperacionResponse,
)
def solicitar_recuperacion(
    request: SolicitarRecuperacionRequest, db: Sesion
) -> SolicitarRecuperacionResponse:
    """
    Solicita un PIN de recuperación de contraseña.

    Se envía un PIN de 6 dígitos al correo del usuario.
    El PIN expira después de un tiempo determinado.
    """
    pedido = cuentas.pedir_recuperacion(db, request.correo)
    if pedido is None:
        return SolicitarRecuperacionResponse(
            mensaje="Si el correo existe, se ha enviado un PIN de recuperación."
        )
    usuario, pin = pedido
    correos.enviar_recuperacion(usuario.correo, usuario.nombre, pin)
    return SolicitarRecuperacionResponse(
        mensaje="Se ha enviado un PIN de recuperación a tu correo. Revisa tu bandeja de entrada."
    )


@rutas.post("/usuarios/validar-pin", summary="Validar PIN de recuperación", response_model=ValidarPinResponse)
def validar_pin(request: ValidarPinRequest, db: Sesion) -> ValidarPinResponse:
    """
    Valida un PIN de recuperación de contraseña.

    Útil para verificar el PIN antes de mostrar el formulario de cambio de contraseña.
    """
    if cuentas.cuenta_del_pin(db, request.correo, request.pin):
        return ValidarPinResponse(valido=True, mensaje="PIN válido. Puedes proceder a cambiar tu contraseña.")
    return ValidarPinResponse(valido=False, mensaje=cuentas.PIN_NO_VALIDO)


@rutas.post(
    "/usuarios/cambiar-contraseña",
    summary="Cambiar contraseña con PIN",
    response_model=CambiarContraseñaResponse,
)
def cambiar_contraseña(request: CambiarContraseñaRequest, db: Sesion) -> CambiarContraseñaResponse:
    """
    Cambia la contraseña usando PIN de recuperación.

    Requiere el PIN válido obtenido de `/usuarios/solicitar-recuperacion`.
    """
    cuentas.cambiar_con_pin(db, request.correo, request.pin, request.nueva_contraseña)
    return CambiarContraseñaResponse(
        mensaje="Contraseña cambiada exitosamente. Ya puedes iniciar sesión con tu nueva contraseña."
    )
