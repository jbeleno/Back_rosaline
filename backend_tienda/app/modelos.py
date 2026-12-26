"""Todas las tablas. Importar este módulo las registra en `Base.metadata` (Alembic y desarrollo)."""

from .auditoria.modelos import AuditLog
from .carritos.modelos import Carrito, DetalleCarrito
from .catalogo.modelos import Categoria, Producto
from .clientes.modelos import Cliente
from .nucleo.base_datos import Base
from .pedidos.modelos import DetallePedido, Pedido
from .usuarios.modelos import Usuario

__all__ = [
    "AuditLog",
    "Base",
    "Carrito",
    "Categoria",
    "Cliente",
    "DetalleCarrito",
    "DetallePedido",
    "Pedido",
    "Producto",
    "Usuario",
]
