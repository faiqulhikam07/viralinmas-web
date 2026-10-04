"""add KlikQRIS MY PG columns to commerce_payments

Revision ID: b2c3d4e5f6a7
Revises: c4a91f2e7b60
Create Date: 2026-10-04
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b2c3d4e5f6a7"
down_revision: Union[str, Sequence[str], None] = "c4a91f2e7b60"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "commerce_payments",
        sa.Column("qr_payload", sa.String(length=2048), nullable=True),
    )
    op.add_column(
        "commerce_payments",
        sa.Column("payable_amount", sa.BigInteger(), nullable=True),
    )
    op.add_column(
        "commerce_payments",
        sa.Column("provider_payload", sa.JSON(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("commerce_payments", "provider_payload")
    op.drop_column("commerce_payments", "payable_amount")
    op.drop_column("commerce_payments", "qr_payload")
