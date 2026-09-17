"""add operations health alerts incidents

Revision ID: a3f6c9b2d5e8
Revises: a1b2c3d4e5f6
Create Date: 2026-09-17
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "a3f6c9b2d5e8"
down_revision: Union[str, None] = "a1b2c3d4e5f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Enum instances are referenced by the columns below; op.create_table emits
# their CREATE TYPE exactly once (repo convention, cf. e3b8f84a91d2). Do NOT
# pre-create them with Enum.create(): the create_table event would emit
# CREATE TYPE a second time and abort the (transactional) migration chain.
HEALTH_STATUS = sa.Enum(
    "HEALTHY", "DEGRADED", "UNHEALTHY", "UNKNOWN",
    name="health_status",
)
ALERT_SEVERITY = sa.Enum(
    "INFO", "WARNING", "CRITICAL",
    name="alert_severity",
)
ALERT_STATUS = sa.Enum(
    "ACTIVE", "ACKNOWLEDGED", "RESOLVED",
    name="alert_status",
)
INCIDENT_SEVERITY = sa.Enum(
    "INFO", "WARNING", "CRITICAL",
    name="incident_severity",
)
INCIDENT_STATUS = sa.Enum(
    "OPEN", "ACKNOWLEDGED", "RESOLVED",
    name="incident_status",
)


def upgrade() -> None:
    op.create_table(
        "health_components",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("component_key", sa.String(length=100), nullable=False),
        sa.Column("component_type", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("status", HEALTH_STATUS, nullable=False),
        sa.Column("message", sa.String(length=255), nullable=True),
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status_changed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("consecutive_failures", sa.Integer(), nullable=False),
        sa.Column("metadata_json", postgresql.JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_health_components_component_key"),
        "health_components",
        ["component_key"],
        unique=True,
    )
    op.create_index(
        op.f("ix_health_components_component_type"),
        "health_components",
        ["component_type"],
        unique=False,
    )
    op.create_index(
        op.f("ix_health_components_status"),
        "health_components",
        ["status"],
        unique=False,
    )

    op.create_table(
        "operational_alerts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("source", sa.String(length=100), nullable=False),
        sa.Column("fingerprint", sa.String(length=128), nullable=False),
        sa.Column("severity", ALERT_SEVERITY, nullable=False),
        sa.Column("status", ALERT_STATUS, nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("message", sa.Text(), nullable=True),
        sa.Column("occurrence_count", sa.Integer(), nullable=False),
        sa.Column("opened_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("acknowledged_by_id", sa.Integer(), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_by_id", sa.Integer(), nullable=True),
        sa.Column("resolution_note", sa.Text(), nullable=True),
        sa.Column("metadata_json", postgresql.JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["acknowledged_by_id"], ["admin_users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["resolved_by_id"], ["admin_users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_operational_alerts_source"),
        "operational_alerts",
        ["source"],
        unique=False,
    )
    op.create_index(
        op.f("ix_operational_alerts_fingerprint"),
        "operational_alerts",
        ["fingerprint"],
        unique=False,
    )
    op.create_index(
        op.f("ix_operational_alerts_severity"),
        "operational_alerts",
        ["severity"],
        unique=False,
    )
    op.create_index(
        op.f("ix_operational_alerts_status"),
        "operational_alerts",
        ["status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_operational_alerts_opened_at"),
        "operational_alerts",
        ["opened_at"],
        unique=False,
    )
    # Deterministic alert dedupe: at most ONE non-resolved alert per
    # (source, fingerprint). Resolved alerts are excluded so the same
    # condition can legitimately re-open a fresh alert later.
    op.create_index(
        "uq_operational_alerts_active_fingerprint",
        "operational_alerts",
        ["source", "fingerprint"],
        unique=True,
        postgresql_where=sa.text("status IN ('ACTIVE', 'ACKNOWLEDGED')"),
    )

    op.create_table(
        "operational_incidents",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("incident_number", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("severity", INCIDENT_SEVERITY, nullable=False),
        sa.Column("status", INCIDENT_STATUS, nullable=False),
        sa.Column("source", sa.String(length=100), nullable=False),
        sa.Column("alert_id", sa.Integer(), nullable=True),
        sa.Column("opened_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("acknowledged_by_id", sa.Integer(), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_by_id", sa.Integer(), nullable=True),
        sa.Column("resolution_note", sa.Text(), nullable=True),
        sa.Column("metadata_json", postgresql.JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["alert_id"], ["operational_alerts.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["acknowledged_by_id"], ["admin_users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["resolved_by_id"], ["admin_users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_operational_incidents_incident_number"),
        "operational_incidents",
        ["incident_number"],
        unique=True,
    )
    op.create_index(
        op.f("ix_operational_incidents_severity"),
        "operational_incidents",
        ["severity"],
        unique=False,
    )
    op.create_index(
        op.f("ix_operational_incidents_status"),
        "operational_incidents",
        ["status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_operational_incidents_source"),
        "operational_incidents",
        ["source"],
        unique=False,
    )
    op.create_index(
        op.f("ix_operational_incidents_alert_id"),
        "operational_incidents",
        ["alert_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_operational_incidents_opened_at"),
        "operational_incidents",
        ["opened_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_operational_incidents_opened_at"), table_name="operational_incidents")
    op.drop_index(op.f("ix_operational_incidents_alert_id"), table_name="operational_incidents")
    op.drop_index(op.f("ix_operational_incidents_source"), table_name="operational_incidents")
    op.drop_index(op.f("ix_operational_incidents_status"), table_name="operational_incidents")
    op.drop_index(op.f("ix_operational_incidents_severity"), table_name="operational_incidents")
    op.drop_index(op.f("ix_operational_incidents_incident_number"), table_name="operational_incidents")
    op.drop_table("operational_incidents")

    op.drop_index("uq_operational_alerts_active_fingerprint", table_name="operational_alerts")
    op.drop_index(op.f("ix_operational_alerts_opened_at"), table_name="operational_alerts")
    op.drop_index(op.f("ix_operational_alerts_status"), table_name="operational_alerts")
    op.drop_index(op.f("ix_operational_alerts_severity"), table_name="operational_alerts")
    op.drop_index(op.f("ix_operational_alerts_fingerprint"), table_name="operational_alerts")
    op.drop_index(op.f("ix_operational_alerts_source"), table_name="operational_alerts")
    op.drop_table("operational_alerts")

    op.drop_index(op.f("ix_health_components_status"), table_name="health_components")
    op.drop_index(op.f("ix_health_components_component_type"), table_name="health_components")
    op.drop_index(op.f("ix_health_components_component_key"), table_name="health_components")
    op.drop_table("health_components")

    bind = op.get_bind()
    for enum_type in (
        INCIDENT_STATUS,
        INCIDENT_SEVERITY,
        ALERT_STATUS,
        ALERT_SEVERITY,
        HEALTH_STATUS,
    ):
        enum_type.drop(bind, checkfirst=True)
