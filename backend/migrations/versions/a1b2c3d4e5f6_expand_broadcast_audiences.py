"""expand broadcast audiences and add package id

Revision ID: a1b2c3d4e5f6
Revises: b04f1a2c3d4e
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a1b2c3d4e5f6"

down_revision: Union[
    str,
    Sequence[str],
    None,
] = "b04f1a2c3d4e"

branch_labels: Union[
    str,
    Sequence[str],
    None,
] = None

depends_on: Union[
    str,
    Sequence[str],
    None,
] = None


def upgrade() -> None:
    op.add_column(
        "broadcast_jobs",
        sa.Column(
            "audience_package_id",
            sa.Integer(),
            nullable=True,
        ),
    )

    op.drop_constraint(
        "ck_broadcast_jobs_audience",
        "broadcast_jobs",
        type_="check",
    )

    op.create_check_constraint(
        "ck_broadcast_jobs_audience",
        "broadcast_jobs",
        "audience IN "
        "('all_users', 'active_members', "
        "'pending', 'package')",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_broadcast_jobs_audience",
        "broadcast_jobs",
        type_="check",
    )

    op.create_check_constraint(
        "ck_broadcast_jobs_audience",
        "broadcast_jobs",
        "audience IN "
        "('all_users', 'active_members')",
    )

    op.drop_column(
        "broadcast_jobs",
        "audience_package_id",
    )
