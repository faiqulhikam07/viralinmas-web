"""drop redundant admin auth token unique constraint

Migration ``5e6f708192a3`` created two independent uniqueness objects on the
same column of ``admin_auth_tokens``: a table-level ``UNIQUE (token_hash)``
constraint (PostgreSQL name ``admin_auth_tokens_token_hash_key``) and a unique
index ``ix_admin_auth_tokens_token_hash``. The ORM model declares the column as
``unique=True, index=True``, which SQLAlchemy renders as the unique index only,
so Alembic autogenerate has reported a permanent ``remove_constraint`` drift and
the ``alembic check`` gate has been failing on every revision from
``5e6f708192a3`` onward.

This migration removes only the redundant constraint. Uniqueness is still
enforced by ``ix_admin_auth_tokens_token_hash``, so no duplicate hashed token
can be inserted, and every token lookup keeps using an index. No column, type,
purpose value, or row changes.

Revision ID: 7a8b9c0d1e2f
Revises: 6f708192a3b4
Create Date: 2026-10-04 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op


revision: str = "7a8b9c0d1e2f"
down_revision: Union[str, None] = "6f708192a3b4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


CONSTRAINT_NAME = "admin_auth_tokens_token_hash_key"
TABLE_NAME = "admin_auth_tokens"


def upgrade() -> None:
    op.drop_constraint(
        CONSTRAINT_NAME,
        TABLE_NAME,
        type_="unique",
    )


def downgrade() -> None:
    op.create_unique_constraint(
        CONSTRAINT_NAME,
        TABLE_NAME,
        ["token_hash"],
    )