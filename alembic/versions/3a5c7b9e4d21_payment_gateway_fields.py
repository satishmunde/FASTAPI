"""payment_gateway_fields

Revision ID: 3a5c7b9e4d21
Revises: 2dd0f27e9632
Create Date: 2026-06-13 13:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '3a5c7b9e4d21'
down_revision: Union[str, None] = '2dd0f27e9632'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add gateway tracking columns to payment_orders for G-ARCH-05
    op.add_column('payment_orders', sa.Column('gateway_order_id', sa.String(length=100), nullable=True))
    op.add_column('payment_orders', sa.Column('payment_session_id', sa.String(length=100), nullable=True))
    op.add_column('payment_orders', sa.Column('gateway_error', sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column('payment_orders', 'gateway_error')
    op.drop_column('payment_orders', 'payment_session_id')
    op.drop_column('payment_orders', 'gateway_order_id')
