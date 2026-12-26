"""La cuenta propia y la gestión de cuentas por la administración."""

from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Path, Query

from ..nucleo.base_datos import Sesion
from ..nucleo.paginacion import Pagina
from . import consultas, cuentas, gestion, modelos
from .esquemas import Usuario, UsuarioUpdate
from .esquemas_sesion import CambiarContraseñaAutenticadoRequest, CambiarContraseñaAutenticadoResponse
from .identidad import Admin, Quien

rutas = APIRouter(prefix="/usuarios", tags=["Usuarios"])

IdUsuario = Annotated[int, Path(description="ID del usuario")]


@rutas.get(
    "/me",
    summary="Obtener usuario actual",
    response_description="Información del usuario autenticado",
    responses={200: {"description": "Información del usuario"}, 401: {"description": "No autenticado"}},
)
def leer_usuarios_me(quien: Quien):  # type: ignore[no-untyped-def]
    """
    Obtiene la información del usuario autenticado actual.

    Requiere autenticación mediante token JWT.
    """
    return {"sub": quien.correo, "id_usuario": quien.id_usuario, "rol": quien.rol, "exp": quien.expira}


@rutas.post(
    "/cambiar-contraseña-autenticado",
    summary="Cambiar contraseña (autenticado)",
    response_model=CambiarContraseñaAutenticadoResponse,
    responses={
        200: {"description": "Contraseña cambiada exitosamente"},
        401: {"description": "No autenticado"},
        400: {"description": "Contraseña actual incorrecta"},
    },
)
def cambiar_contraseña_autenticado(
    request: CambiarContraseñaAutenticadoRequest, quien: Quien, db: Sesion
) -> CambiarContraseñaAutenticadoResponse:
    """
    Cambia la contraseña de un usuario autenticado.

    Requiere la contraseña actual para validar la identidad.
    Solo puedes cambiar tu propia contraseña.
    """
    cuentas.cambiar_contraseña(db, quien.id_usuario, request.contraseña_actual, request.nueva_contraseña)
    return CambiarContraseñaAutenticadoResponse(mensaje="Contraseña cambiada exitosamente.")


@rutas.get(
    "/",
    summary="Listar usuarios",
    response_model=list[Usuario],
    responses={
        200: {"description": "Lista de usuarios"},
        401: {"description": "No autenticado"},
        403: {"description": "Solo administradores"},
    },
)
def listar_usuarios(
    _: Admin,
    db: Sesion,
    pagina: Pagina,
    rol: Annotated[str | None, Query(description="Filtrar por rol (cliente, admin, super_admin)")] = None,
    correo: Annotated[str | None, Query(description="Filtrar por correo (búsqueda parcial)")] = None,
    email_verificado: Annotated[
        str | None, Query(description="Filtrar por estado de verificación (S, N)")
    ] = None,
) -> Sequence[modelos.Usuario]:
    """
    Lista todos los usuarios con filtros opcionales y paginación.

    **Solo accesible para administradores.**
    Los administradores pueden ver todos los usuarios, incluyendo otros administradores,
    pero no pueden modificar o eliminar a otros administradores.

    Filtros disponibles:
    - **rol**: Filtrar por rol (cliente, admin, super_admin)
    - **correo**: Búsqueda parcial por correo electrónico
    - **email_verificado**: Filtrar por estado de verificación (S, N)
    """
    return consultas.listar(db, pagina, rol, correo, email_verificado)


@rutas.get(
    "/{usuario_id}",
    summary="Obtener usuario por ID",
    response_model=Usuario,
    responses={
        200: {"description": "Usuario encontrado"},
        404: {"description": "Usuario no encontrado"},
        401: {"description": "No autenticado"},
        403: {"description": "Solo administradores"},
    },
)
def obtener_usuario(usuario_id: IdUsuario, _: Admin, db: Sesion) -> modelos.Usuario:
    """
    Obtiene un usuario específico por su ID.

    **Solo accesible para administradores o super administradores.**

    Retorna la misma información que GET /usuarios/, pero para un usuario específico.
    Útil para cargar los datos de un usuario antes de actualizarlo.

    **Campos retornados**:
    - `id_usuario`: ID del usuario
    - `correo`: Correo electrónico
    - `rol`: Rol del usuario (cliente, admin, super_admin)
    - `fecha_creacion`: Fecha de creación de la cuenta
    - `email_verificado`: Estado de verificación (S, N)
    """
    return consultas.obtener(db, usuario_id)


@rutas.put(
    "/{usuario_id}",
    summary="Actualizar usuario",
    response_model=Usuario,
    responses={
        200: {"description": "Usuario actualizado exitosamente"},
        404: {"description": "Usuario no encontrado"},
        401: {"description": "No autenticado"},
        403: {"description": "Solo administradores o no puedes modificar a otro administrador"},
    },
)
def actualizar_usuario(
    usuario_id: IdUsuario, usuario: UsuarioUpdate, quien: Admin, db: Sesion
) -> modelos.Usuario:
    """
    Actualiza un usuario existente.

    **Solo accesible para administradores o super administradores.**

    **Restricciones**:
    - **Admin**:
      - Puede modificar su propia cuenta
      - Puede modificar usuarios con rol "cliente"
      - NO puede modificar a otros administradores o super administradores
      - NO puede modificar email_verificado
    - **Super Admin**:
      - Puede modificar a todos los usuarios (admin, super_admin, cliente)
      - Puede modificar email_verificado (útil para correos genéricos)
      - NO puede cambiar su propio rol (debe mantener "super_admin")

    **Nota**: Todos los campos son opcionales. Solo se actualizarán los campos que se proporcionen en el body.
    """
    return gestion.actualizar(db, usuario_id, usuario, quien)
