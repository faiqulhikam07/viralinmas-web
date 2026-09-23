"""add price to product_offers

Revision ID: f7a8b9c0d1e2
Revises: e3b8f84a91d2
Create Date: 2026-09-23
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f7a8b9c0d1e2"
down_revision: Union[str, Sequence[str], None] = "f5b7d9e1c3a8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "product_offers",
        sa.Column("price", sa.Integer(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("product_offers", "price")
