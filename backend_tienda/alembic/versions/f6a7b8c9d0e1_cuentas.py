"""cuentas: verificación booleana, PIN con huella, intentos en su tabla y varias direcciones por cliente

Revision ID: f6a7b8c9d0e1
Revises: e5f6a7b8c9d0

"""

import sqlalchemy as sa
from alembic import op

revision = "f6a7b8c9d0e1"
down_revision = "e5f6a7b8c9d0"
branch_labels = None
depends_on = None

AUDITADAS = [
    "usuarios", "clientes", "categorias", "productos", "pedidos", "detalle_pedidos", "carrito", "detalle_carrito",
]  # fmt: skip


def upgrade() -> None:
    # La última migración de la serie pone los triggers nuevos: aquí no hay cambios de nadie que auditar
    for tabla in AUDITADAS:
        op.execute(f"DROP TRIGGER IF EXISTS audit_trigger ON {tabla}")

    repetidos = op.get_bind().scalar(
        sa.text("SELECT count(*) FROM (SELECT 1 FROM usuarios GROUP BY lower(correo) HAVING count(*) > 1) x")
    )
    if repetidos:
        raise RuntimeError(
            f"Hay {repetidos} correos que solo se distinguen en las mayúsculas: une esas cuentas antes de migrar"
        )
    for indice in ("ix_usuarios_correo", "ix_usuarios_id_usuario", "ix_usuarios_token_confirmacion"):
        op.drop_index(indice, table_name="usuarios")
    op.execute("CREATE UNIQUE INDEX uq_usuarios_correo ON usuarios (lower(correo))")

    op.add_column("usuarios", sa.Column("verificado", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.execute("UPDATE usuarios SET verificado = (email_verificado = 'S')")
    op.alter_column("usuarios", "verificado", server_default=None)
    op.add_column("usuarios", sa.Column("sesiones_desde", sa.TIMESTAMP(timezone=True)))
    op.alter_column("usuarios", "rol", type_=sa.String(20))
    op.execute(
        "ALTER TABLE usuarios ALTER fecha_creacion TYPE timestamptz USING fecha_creacion AT TIME ZONE 'UTC'"
    )
    # Quien se registra elige la contraseña al confirmar el correo: hasta entonces no hay
    op.alter_column("usuarios", "contraseña", nullable=True)
    # Los PIN duran 15 minutos: quien tuviera uno a medias pide otro
    for columna in (
        "email_verificado", "token_confirmacion", "token_confirmacion_expira", "token_reset", "token_reset_expira",
        "login_intentos", "login_bloqueado_hasta", "intentos_confirmacion", "intentos_reset", "pin_fallos",
        "pin_bloqueado_hasta",
    ):  # fmt: skip
        op.drop_column("usuarios", columna)

    op.create_table(
        "pines",
        sa.Column(
            "id_usuario", sa.Integer(), sa.ForeignKey("usuarios.id_usuario", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column("huella", sa.String(64), nullable=False),
        sa.Column("expira", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column("fallos", sa.Integer(), nullable=False),
    )
    op.create_table(
        "intentos",
        sa.Column("clave", sa.String(200), primary_key=True),
        sa.Column("cuenta", sa.Integer(), nullable=False),
        sa.Column("hasta", sa.TIMESTAMP(timezone=True), nullable=False),
    )
    op.create_index("ix_intentos_hasta", "intentos", ["hasta"])

    op.create_table(
        "direcciones",
        sa.Column("id_direccion", sa.Integer(), primary_key=True),
        sa.Column(
            "id_cliente", sa.Integer(), sa.ForeignKey("clientes.id_cliente", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("direccion", sa.String(255), nullable=False),
        sa.Column("indicaciones", sa.String(255)),
        sa.Column("principal", sa.Boolean(), nullable=False),
    )
    op.create_index("ix_direcciones_id_cliente", "direcciones", ["id_cliente"])
    op.create_index(
        "uq_direcciones_principal",
        "direcciones",
        ["id_cliente"],
        unique=True,
        postgresql_where=sa.text("principal"),
    )
    op.execute(
        """
        INSERT INTO direcciones (id_cliente, direccion, indicaciones, principal)
        SELECT id_cliente, left(btrim(direccion), 255), nullif(substr(btrim(direccion), 256, 255), ''), true
        FROM clientes WHERE btrim(coalesce(direccion, '')) <> ''
        """
    )
    op.drop_column("clientes", "direccion")
    op.alter_column("clientes", "telefono", type_=sa.String(20))
    op.execute(
        """
        ALTER TABLE clientes
            ALTER fecha_registro TYPE timestamptz USING coalesce(fecha_registro AT TIME ZONE 'UTC', now()),
            ALTER fecha_registro SET NOT NULL
        """
    )
    op.drop_index("ix_clientes_id_cliente", table_name="clientes")
    op.drop_index("ix_clientes_id_usuario", table_name="clientes")
    op.create_unique_constraint("clientes_id_usuario_key", "clientes", ["id_usuario"])


def downgrade() -> None:
    raise NotImplementedError("La versión anterior guardaba los PIN en claro: para volver, restaura una copia")
