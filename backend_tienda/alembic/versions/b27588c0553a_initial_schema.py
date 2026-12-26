"""initial_schema

Revision ID: b27588c0553a
Revises:
Create Date: 2025-01-19 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = 'b27588c0553a'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _indexes(table: str, *columns: str, unique: tuple[str, ...] = ()) -> None:
    for column in columns:
        op.create_index(f'ix_{table}_{column}', table, [column], unique=column in unique)


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'usuarios',
        sa.Column('id_usuario', sa.Integer(), primary_key=True),
        sa.Column('correo', sa.String(255), nullable=False),
        sa.Column('contraseña', sa.String(255), nullable=False),
        sa.Column('rol', sa.String(50), nullable=False),
        sa.Column('fecha_creacion', sa.TIMESTAMP(), nullable=False),
        sa.Column('email_verificado', sa.String(1), nullable=False),
        sa.Column('token_confirmacion', sa.String(255)),
        sa.Column('token_confirmacion_expira', sa.TIMESTAMP()),
        sa.Column('token_reset', sa.String(6)),
        sa.Column('token_reset_expira', sa.TIMESTAMP()),
        sa.CheckConstraint("rol IN ('cliente', 'admin', 'super_admin')", name='check_rol_valido'),
        sa.CheckConstraint("email_verificado IN ('S', 'N')", name='check_email_verificado'),
    )
    _indexes('usuarios', 'id_usuario', 'correo', 'token_confirmacion', unique=('correo',))

    op.create_table(
        'categorias',
        sa.Column('id_categoria', sa.Integer(), primary_key=True),
        sa.Column('descripcion_corta', sa.String(255), nullable=False),
        sa.Column('descripcion_larga', sa.Text()),
        sa.Column('estado', sa.String(20)),
        sa.Column('nombre', sa.String(255), nullable=False),
        sa.CheckConstraint("estado IN ('activo', 'inactivo')", name='check_categoria_estado'),
    )
    _indexes('categorias', 'id_categoria', 'estado')

    op.create_table(
        'clientes',
        sa.Column('id_cliente', sa.Integer(), primary_key=True),
        sa.Column('id_usuario', sa.Integer(), sa.ForeignKey('usuarios.id_usuario'), nullable=False),
        sa.Column('nombre', sa.String(255), nullable=False),
        sa.Column('apellido', sa.String(255), nullable=False),
        sa.Column('telefono', sa.String(15)),
        sa.Column('direccion', sa.Text()),
        sa.Column('fecha_registro', sa.TIMESTAMP()),
    )
    _indexes('clientes', 'id_cliente', 'id_usuario', unique=('id_usuario',))

    op.create_table(
        'productos',
        sa.Column('id_producto', sa.Integer(), primary_key=True),
        sa.Column('id_categoria', sa.Integer(), sa.ForeignKey('categorias.id_categoria'), nullable=False),
        sa.Column('nombre', sa.String(255), nullable=False),
        sa.Column('descripcion', sa.Text(), nullable=False),
        sa.Column('cantidad', sa.Integer(), nullable=False),
        sa.Column('precio', sa.Numeric(10, 2), nullable=False),
        sa.Column('imagen_url', sa.String(255)),
        sa.Column('estado', sa.String(20)),
        sa.CheckConstraint('precio > 0', name='check_precio_positivo'),
        sa.CheckConstraint('cantidad >= 0', name='check_cantidad_no_negativa'),
        sa.CheckConstraint("estado IN ('activo', 'inactivo')", name='check_producto_estado'),
    )
    _indexes('productos', 'id_producto', 'id_categoria', 'estado')
    op.create_index('idx_producto_categoria_estado', 'productos', ['id_categoria', 'estado'])

    op.create_table(
        'pedidos',
        sa.Column('id_pedido', sa.Integer(), primary_key=True),
        sa.Column('id_cliente', sa.Integer(), sa.ForeignKey('clientes.id_cliente'), nullable=False),
        sa.Column('estado', sa.String(20)),
        sa.Column('direccion_envio', sa.Text(), nullable=False),
        sa.Column('fecha_pedido', sa.TIMESTAMP()),
        sa.Column('metodo_pago', sa.String(50)),
        sa.CheckConstraint(
            "estado IN ('pendiente', 'Pago confirmado', 'En preparación', 'En domicilio', "
            "'Listo para recoger', 'Entregado')",
            name='check_pedido_estado',
        ),
        sa.CheckConstraint("metodo_pago IN ('PayPal', 'Tarjeta', 'Efectivo')", name='check_metodo_pago'),
    )
    _indexes('pedidos', 'id_pedido', 'id_cliente', 'estado', 'fecha_pedido')
    op.create_index('idx_pedido_cliente_estado', 'pedidos', ['id_cliente', 'estado'])
    op.create_index('idx_pedido_fecha_estado', 'pedidos', ['fecha_pedido', 'estado'])

    op.create_table(
        'carrito',
        sa.Column('id_carrito', sa.Integer(), primary_key=True),
        sa.Column('id_cliente', sa.Integer(), sa.ForeignKey('clientes.id_cliente'), nullable=False),
        sa.Column('fecha_creacion', sa.TIMESTAMP()),
        sa.Column('estado', sa.String(20)),
        sa.CheckConstraint("estado IN ('activo', 'inactivo', 'completado')", name='check_carrito_estado'),
    )
    _indexes('carrito', 'id_carrito', 'id_cliente', 'estado')
    op.create_index('idx_carrito_cliente_estado', 'carrito', ['id_cliente', 'estado'])

    for table, pk, parent, parent_table in (
        ('detalle_pedidos', 'id_detalle', 'id_pedido', 'pedidos'),
        ('detalle_carrito', 'id_detalle_carrito', 'id_carrito', 'carrito'),
    ):
        prefix = 'check_detalle_pedido' if table == 'detalle_pedidos' else 'check_detalle_carrito'
        op.create_table(
            table,
            sa.Column(pk, sa.Integer(), primary_key=True),
            sa.Column(parent, sa.Integer(), sa.ForeignKey(f'{parent_table}.{parent}'), nullable=False),
            sa.Column('id_producto', sa.Integer(), sa.ForeignKey('productos.id_producto'), nullable=False),
            sa.Column('cantidad', sa.Integer(), nullable=False),
            sa.Column('precio_unitario', sa.Numeric(10, 2), nullable=False),
            sa.Column('subtotal', sa.Numeric(10, 2)),
            sa.CheckConstraint('cantidad > 0', name=f'{prefix}_cantidad'),
            sa.CheckConstraint('cantidad <= 1000', name=f'{prefix}_cantidad_max'),
            sa.CheckConstraint('precio_unitario > 0', name=f'{prefix}_precio'),
            sa.CheckConstraint('subtotal >= 0', name=f'{prefix}_subtotal'),
        )
        _indexes(table, pk, parent)

    op.create_table(
        'audit_log',
        sa.Column('id_audit', sa.Integer(), primary_key=True),
        sa.Column('tabla_nombre', sa.String(100), nullable=False),
        sa.Column('registro_id', sa.Integer(), nullable=False),
        sa.Column('accion', sa.String(10), nullable=False),
        sa.Column('usuario_id', sa.Integer(), sa.ForeignKey('usuarios.id_usuario')),
        sa.Column('usuario_email', sa.String(255)),
        sa.Column('ip_address', sa.String(45)),
        sa.Column('endpoint', sa.String(255)),
        sa.Column('datos_anteriores', postgresql.JSONB()),
        sa.Column('datos_nuevos', postgresql.JSONB()),
        sa.Column('cambios', postgresql.JSONB()),
        sa.Column('fecha_accion', sa.TIMESTAMP(), nullable=False),
        sa.Column('metadata', postgresql.JSONB()),
    )
    _indexes('audit_log', 'id_audit', 'tabla_nombre', 'registro_id', 'accion', 'usuario_id', 'fecha_accion')


def downgrade() -> None:
    """Downgrade schema."""
    for table in ('audit_log', 'detalle_carrito', 'detalle_pedidos', 'carrito', 'pedidos',
                  'productos', 'clientes', 'categorias', 'usuarios'):
        op.drop_table(table)
