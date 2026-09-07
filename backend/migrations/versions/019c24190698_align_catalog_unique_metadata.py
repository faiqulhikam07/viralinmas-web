"""align catalog unique metadata

Revision ID: 019c24190698
Revises: a3a388ef6d20
Create Date: 2026-09-07 02:57:03.933910
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '019c24190698'
down_revision: Union[str, None] = 'a3a388ef6d20'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_constraint(
        "products_slug_key",
        "products",
        type_="unique",
    )
    op.drop_constraint(
        "capabilities_key_key",
        "capabilities",
        type_="unique",
    )
    op.drop_constraint(
        "product_offers_slug_key",
        "product_offers",
        type_="unique",
    )


def downgrade() -> None:
    op.create_unique_constraint(
        "products_slug_key",
        "products",
        ["slug"],
    )
    op.create_unique_constraint(
        "capabilities_key_key",
        "capabilities",
        ["key"],
    )
    op.create_unique_constraint(
        "product_offers_slug_key",
        "product_offers",
        ["slug"],
    )
