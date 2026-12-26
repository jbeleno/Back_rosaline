"""add login and pin attempt counters

Revision ID: d4e5f6a7b8c9
Revises: c3d4e5f6a7b8
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "d4e5f6a7b8c9"
down_revision: Union[str, None] = "c3d4e5f6a7b8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

CONTADORES = ("login_intentos", "intentos_confirmacion", "intentos_reset", "pin_fallos")
BLOQUEOS = ("login_bloqueado_hasta", "pin_bloqueado_hasta")


def upgrade() -> None:
    for nombre in CONTADORES:
        op.add_column("usuarios", sa.Column(nombre, sa.Integer(), server_default="0", nullable=False))
    for nombre in BLOQUEOS:
        op.add_column("usuarios", sa.Column(nombre, sa.TIMESTAMP(), nullable=True))


def downgrade() -> None:
    for nombre in (*BLOQUEOS, *CONTADORES):
        op.drop_column("usuarios", nombre)
