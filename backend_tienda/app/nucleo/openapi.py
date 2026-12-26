"""Textos y esquema de seguridad de la documentación (/docs)."""

from typing import Any

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi

DESCRIPCION = """
API REST para la tienda online de Rosaline Bakery.

## Características

* **Autenticación JWT**: Sistema de autenticación basado en tokens JWT
* **Roles**: Sistema de roles (cliente, admin, super_admin)
* **Auditoría**: Registro completo de cambios en la base de datos
* **Confirmación de email**: Sistema de verificación de cuentas
* **Recuperación de contraseña**: Sistema de recuperación mediante PIN

## Autenticación

La mayoría de los endpoints requieren autenticación. Para autenticarte:

1. Registra un usuario en `/usuarios/`
2. Confirma tu cuenta con el token recibido por email
3. Inicia sesión en `/login` para obtener un token JWT
4. Usa el token en el header: `Authorization: Bearer <token>`

## Permisos

* **Público**: Catálogo (productos, categorías), registro, login
* **Cliente**: Gestión de su propio perfil, pedidos y carritos
* **Admin**: Acceso completo a todos los recursos
"""

ETIQUETAS = [
    {"name": nombre, "description": descripcion}
    for nombre, descripcion in {
        "Sistema": "Endpoints del sistema: health check e información general.",
        "Autenticación": "Endpoints para registro, login y gestión de sesiones. "
        "Incluye confirmación de cuenta y recuperación de contraseña.",
        "Usuarios": "Gestión de usuarios. "
        "Solo administradores pueden listar, actualizar o eliminar usuarios.",
        "Clientes": "Gestión de perfiles de clientes. Los clientes pueden gestionar su propio perfil.",
        "Categorías": "Gestión de categorías de productos. Las categorías son públicas para lectura, "
        "pero solo administradores pueden modificarlas.",
        "Productos": "Gestión de productos del catálogo. Los productos son públicos para lectura, "
        "pero solo administradores pueden modificarlos.",
        "Pedidos": "Gestión de pedidos. Los clientes pueden crear y ver sus propios pedidos, "
        "los administradores tienen acceso completo.",
        "Carritos": "Gestión de carritos de compra. Los clientes pueden gestionar sus propios carritos.",
        "Auditoría": "Logs de auditoría del sistema. Solo accesible para administradores.",
    }.items()
]

BEARER = {
    "type": "http",
    "scheme": "bearer",
    "bearerFormat": "JWT",
    "description": "Ingresa el token JWT obtenido del endpoint /login. Formato: Bearer <token>",
}


def documentar_seguridad(app: FastAPI) -> None:
    """En /docs se pega el token en vez de rellenar el formulario OAuth2, que /login no admite."""

    def esquema() -> dict[str, Any]:
        if app.openapi_schema is None:
            app.openapi_schema = get_openapi(
                title=app.title,
                version=app.version,
                description=app.description,
                routes=app.routes,
                tags=app.openapi_tags,
            )
            app.openapi_schema["components"]["securitySchemes"] = {"Bearer": BEARER}
        return app.openapi_schema

    app.openapi = esquema  # type: ignore[method-assign]
