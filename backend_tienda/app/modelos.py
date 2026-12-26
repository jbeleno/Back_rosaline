"""Todas las tablas. Importar este módulo las registra en `Base.metadata`, que es lo que mira Alembic."""

from .agenda.modelos import Cierre
from .auditoria.modelos import AuditLog
from .carritos.modelos import LineaCarrito
from .catalogo.modelos import Categoria, Producto
from .clientes.modelos import Cliente, Direccion
from .nucleo.base_datos import Base
from .pagos.modelos import Pago
from .pedidos.modelos import CambioDeEstado, LineaPedido, Pedido
from .usuarios.modelos import Intentos, Pin, Usuario

__all__ = [
    "AuditLog",
    "Base",
    "CambioDeEstado",
    "Categoria",
    "Cierre",
    "Cliente",
    "Direccion",
    "Intentos",
    "LineaCarrito",
    "LineaPedido",
    "Pago",
    "Pedido",
    "Pin",
    "Producto",
    "Usuario",
]
