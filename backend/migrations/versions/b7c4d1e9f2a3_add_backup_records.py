"""add backup records

Revision ID: b7c4d1e9f2a3
Revises: a3f6c9b2d5e8
Create Date: 2026-09-17
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "b7c4d1e9f2a3"
down_revision: Union[str, None] = "a3f6c9b2d5e8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Enum labels use MEMBER NAMES, matching SQLAlchemy's default Enum binding
# and the operations migration convention (cf. a3f6c9b2d5e8). op.create_table
# emits each CREATE TYPE exactly once; do NOT pre-create with Enum.create().
BACKUP_STATUS = sa.Enum(
    "RUNNING", "COMPLETED", "FAILED",
    name="backup_status",
)
OFFSERVER_STATUS = sa.Enum(
    "PENDING", "UPLOADED", "FAILED", "SKIPPED",
    name="offserver_status",
)
BACKUP_KIND = sa.Enum(
    "POSTGRES_CUSTOM",
    name="backup_kind",
)


def upgrade() -> None:
    op.create_table(
        "backup_records",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("backup_key", sa.String(length=64), nullable=False),
        sa.Column("kind", BACKUP_KIND, nullable=False),
        sa.Column("status", BACKUP_STATUS, nullable=False),
        sa.Column("database_name", sa.String(length=100), nullable=False),
        sa.Column("database_host", sa.String(length=100), nullable=False),
        sa.Column("database_port", sa.Integer(), nullable=False),
        sa.Column("database_user", sa.String(length=100), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=True),
        sa.Column("size_bytes", sa.BigInteger(), nullable=True),
        sa.Column("checksum_sha256", sa.String(length=64), nullable=True),
        sa.Column("format", sa.String(length=32), nullable=False),
        sa.Column("alembic_revision", sa.String(length=64), nullable=True),
        sa.Column("offserver_status", OFFSERVER_STATUS, nullable=False),
        sa.Column("offserver_key", sa.String(length=255), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("restore_tested_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_summary", sa.Text(), nullable=True),
        sa.Column("metadata_json", postgresql.JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_backup_records_backup_key"), "backup_records", ["backup_key"], unique=True)
    op.create_index(op.f("ix_backup_records_status"), "backup_records", ["status"], unique=False)
    op.create_index(op.f("ix_backup_records_created_at"), "backup_records", ["created_at"], unique=False)


def downgrade() -> None:
    bind = op.get_bind()
    record_count = bind.execute(
        sa.text("SELECT count(*) FROM backup_records")
    ).scalar_one()
    if record_count:
        raise RuntimeError(
            "Refusing downgrade: backup_records contains operational history. "
            "Export and explicitly remove those records before retrying."
        )

    op.drop_index(op.f("ix_backup_records_created_at"), table_name="backup_records")
    op.drop_index(op.f("ix_backup_records_status"), table_name="backup_records")
    op.drop_index(op.f("ix_backup_records_backup_key"), table_name="backup_records")
    op.drop_table("backup_records")

    for enum_type in (
        BACKUP_KIND,
        OFFSERVER_STATUS,
        BACKUP_STATUS,
    ):
        enum_type.drop(bind, checkfirst=True)
