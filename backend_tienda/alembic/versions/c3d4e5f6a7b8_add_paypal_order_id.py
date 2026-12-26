"""add paypal_order_id to pedidos

Revision ID: c3d4e5f6a7b8
Revises: a1b2c3d4e5f6
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "c3d4e5f6a7b8"
down_revision: Union[str, None] = "a1b2c3d4e5f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("pedidos", sa.Column("paypal_order_id", sa.String(64), nullable=True))
    op.create_unique_constraint("uq_pedidos_paypal_order_id", "pedidos", ["paypal_order_id"])


def downgrade() -> None:
    op.drop_constraint("uq_pedidos_paypal_order_id", "pedidos", type_="unique")
    op.drop_column("pedidos", "paypal_order_id")
