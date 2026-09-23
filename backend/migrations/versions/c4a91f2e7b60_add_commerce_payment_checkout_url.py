"""add commerce payment checkout url

Revision ID: c4a91f2e7b60
Revises: e6d2a70c9b13
Create Date: 2026-09-23
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c4a91f2e7b60"
down_revision: Union[str, Sequence[str], None] = "e6d2a70c9b13"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "commerce_payments",
        sa.Column("checkout_url", sa.String(length=2048), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("commerce_payments", "checkout_url")
