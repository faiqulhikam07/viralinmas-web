"""add admin_login_attempts table for rate limiting

Revision ID: 1a2b3c4d5e6f
Revises: e8d7c6b5a4f3
Create Date: 2026-10-01 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '1a2b3c4d5e6f'
down_revision: Union[str, None] = 'e8d7c6b5a4f3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('admin_login_attempts',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('identifier', sa.String(length=100), nullable=False),
        sa.Column('attempt_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('success', sa.Boolean(), nullable=False, server_default=sa.text('false')),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_admin_login_attempts_identifier'), 'admin_login_attempts', ['identifier'], unique=False)
    op.create_index(op.f('ix_admin_login_attempts_attempt_at'), 'admin_login_attempts', ['attempt_at'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_admin_login_attempts_attempt_at'), table_name='admin_login_attempts')
    op.drop_index(op.f('ix_admin_login_attempts_identifier'), table_name='admin_login_attempts')
    op.drop_table('admin_login_attempts')