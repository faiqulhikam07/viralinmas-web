"""add bot provisioning jobs

Revision ID: a4f1c2d3e5b6
Revises: d9a4e6f1b2c3
Create Date: 2026-09-25 12:00:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a4f1c2d3e5b6"
down_revision: Union[str, Sequence[str], None] = "d9a4e6f1b2c3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


bot_provisioning_job_state = sa.Enum(
    "PENDING", "RUNNING", "SUCCEEDED", "FAILED", "CANCELLED",
    name="bot_provisioning_job_state",
)


def _validate_existing_rental_identity(bind: sa.Connection) -> None:
    mismatch = bind.execute(
        sa.text(
            """
            SELECT re.id
            FROM rental_entitlements AS re
            JOIN commerce_purchases AS purchase
              ON purchase.id = re.purchase_id
            WHERE purchase.customer_id <> re.customer_id
               OR purchase.order_id <> re.order_id
               OR purchase.product_id <> re.product_id
               OR purchase.plan_id <> re.plan_id
               OR purchase.offer_id <> re.offer_id
            LIMIT 1
            """
        )
    ).first()
    if mismatch is not None:
        raise RuntimeError(
            "Cannot add provisioning integrity: existing rental entitlement mismatch."
        )


def _validate_existing_definition_product(bind: sa.Connection) -> None:
    mismatch = bind.execute(
        sa.text(
            """
            SELECT definition.id
            FROM bot_definitions AS definition
            JOIN products AS product
              ON product.id = definition.product_id
            WHERE definition.product_id IS NULL
            LIMIT 1
            """
        )
    ).first()
    if mismatch is not None:
        raise RuntimeError(
            "Cannot add provisioning integrity: existing BotDefinition mismatch."
        )


def upgrade() -> None:
    bind = op.get_bind()
    _validate_existing_rental_identity(bind)
    _validate_existing_definition_product(bind)

    with op.batch_alter_table(
        "bot_definitions",
    ) as batch_op:
        batch_op.create_unique_constraint(
            "uq_bot_definitions_id_product",
            ["id", "product_id"],
        )

    with op.batch_alter_table(
        "rental_entitlements",
    ) as batch_op:
        batch_op.create_unique_constraint(
            "uq_rental_entitlements_id_identity",
            ["id", "customer_id", "product_id", "plan_id", "offer_id"],
        )

    op.create_table(
        "bot_provisioning_jobs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("job_reference", sa.String(length=32), nullable=False),
        sa.Column("rental_entitlement_id", sa.Integer(), nullable=False),
        sa.Column("customer_id", sa.Integer(), nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=False),
        sa.Column("plan_id", sa.Integer(), nullable=False),
        sa.Column("offer_id", sa.Integer(), nullable=False),
        sa.Column("bot_definition_id", sa.Integer(), nullable=False),
        sa.Column("selected_release_id", sa.Integer(), nullable=False),
        sa.Column("selected_release_version", sa.String(length=64), nullable=False),
        sa.Column("bot_instance_id", sa.Integer(), nullable=True),
        sa.Column(
            "state",
            bot_provisioning_job_state,
            server_default="PENDING",
            nullable=False,
        ),
        sa.Column(
            "attempt_count",
            sa.Integer(),
            server_default="0",
            nullable=False,
        ),
        sa.Column("last_error_code", sa.String(length=40), nullable=True),
        sa.Column("requested_by_admin_id", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "attempt_count >= 0",
            name="ck_bot_provisioning_jobs_attempt_count",
        ),
        sa.CheckConstraint(
            "state IN ('PENDING','RUNNING','SUCCEEDED','FAILED','CANCELLED')",
            name="ck_bot_provisioning_jobs_state",
        ),
        sa.ForeignKeyConstraint(
            ["bot_instance_id"],
            ["bot_instances.id"],
            name="fk_bot_provisioning_jobs_bot_instance",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["customer_id"],
            ["customers.id"],
            name="fk_bot_provisioning_jobs_customer",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["product_id"],
            ["products.id"],
            name="fk_bot_provisioning_jobs_product",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["plan_id"],
            ["product_plans.id"],
            name="fk_bot_provisioning_jobs_plan",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["offer_id"],
            ["product_offers.id"],
            name="fk_bot_provisioning_jobs_offer",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["requested_by_admin_id"],
            ["admin_users.id"],
            name="fk_bot_provisioning_jobs_requested_by",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["rental_entitlement_id", "customer_id", "product_id", "plan_id", "offer_id"],
            [
                "rental_entitlements.id",
                "rental_entitlements.customer_id",
                "rental_entitlements.product_id",
                "rental_entitlements.plan_id",
                "rental_entitlements.offer_id",
            ],
            name="fk_bot_provisioning_jobs_entitlement_identity",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["bot_definition_id", "product_id"],
            ["bot_definitions.id", "bot_definitions.product_id"],
            name="fk_bot_provisioning_jobs_definition_product",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["selected_release_id", "bot_definition_id"],
            ["bot_definition_releases.id", "bot_definition_releases.definition_id"],
            name="fk_bot_provisioning_jobs_release_definition",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("job_reference"),
    )
    op.create_index(
        op.f("ix_bot_provisioning_jobs_job_reference"),
        "bot_provisioning_jobs",
        ["job_reference"],
        unique=False,
    )
    for column in (
        "rental_entitlement_id",
        "customer_id",
        "bot_definition_id",
        "selected_release_id",
        "bot_instance_id",
        "state",
        "requested_by_admin_id",
    ):
        op.create_index(
            op.f(f"ix_bot_provisioning_jobs_{column}"),
            "bot_provisioning_jobs",
            [column],
            unique=False,
        )
    op.create_index(
        "ix_bot_provisioning_jobs_entitlement_state",
        "bot_provisioning_jobs",
        ["rental_entitlement_id", "state"],
        unique=False,
    )
    op.create_index(
        "ix_bot_provisioning_jobs_state_created",
        "bot_provisioning_jobs",
        ["state", "created_at"],
        unique=False,
    )
    op.create_index(
        "ux_bot_provisioning_jobs_one_active_per_entitlement",
        "bot_provisioning_jobs",
        ["rental_entitlement_id"],
        unique=True,
        postgresql_where=sa.text("state IN ('PENDING','RUNNING')"),
        sqlite_where=sa.text("state IN ('PENDING','RUNNING')"),
    )


def downgrade() -> None:
    op.drop_index(
        "ux_bot_provisioning_jobs_one_active_per_entitlement",
        table_name="bot_provisioning_jobs",
    )
    op.drop_index(
        "ix_bot_provisioning_jobs_state_created",
        table_name="bot_provisioning_jobs",
    )
    op.drop_index(
        "ix_bot_provisioning_jobs_entitlement_state",
        table_name="bot_provisioning_jobs",
    )
    for column in (
        "requested_by_admin_id",
        "state",
        "bot_instance_id",
        "selected_release_id",
        "bot_definition_id",
        "customer_id",
        "rental_entitlement_id",
    ):
        op.drop_index(
            op.f(f"ix_bot_provisioning_jobs_{column}"),
            table_name="bot_provisioning_jobs",
        )
    op.drop_index(
        op.f("ix_bot_provisioning_jobs_job_reference"),
        table_name="bot_provisioning_jobs",
    )
    op.drop_table("bot_provisioning_jobs")
    bot_provisioning_job_state.drop(op.get_bind(), checkfirst=True)

    with op.batch_alter_table("rental_entitlements") as batch_op:
        batch_op.drop_constraint(
            "uq_rental_entitlements_id_identity",
            type_="unique",
        )
    with op.batch_alter_table("bot_definitions") as batch_op:
        batch_op.drop_constraint(
            "uq_bot_definitions_id_product",
            type_="unique",
        )
