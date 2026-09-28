import enum
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class BotProvisioningJobState(str, enum.Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


TERMINAL_PROVISIONING_STATES = frozenset(
    {
        BotProvisioningJobState.SUCCEEDED,
        BotProvisioningJobState.FAILED,
        BotProvisioningJobState.CANCELLED,
    }
)

ACTIVE_PROVISIONING_STATES = frozenset(
    {
        BotProvisioningJobState.PENDING,
        BotProvisioningJobState.RUNNING,
    }
)


class BotProvisioningJob(Base):
    """Provider-neutral rental provisioning request (control-plane only).

    A job freezes the commercial identity (entitlement/customer/product/plan)
    and the selected definition/release at creation time. It never stores
    secrets, tokens, paths, commands, or provider payloads. Runtime execution
    and BotInstance binding belong to a future trusted executor.
    """

    __tablename__ = "bot_provisioning_jobs"
    __table_args__ = (
        UniqueConstraint("job_reference"),
        ForeignKeyConstraint(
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
        ForeignKeyConstraint(
            ["bot_definition_id", "product_id"],
            ["bot_definitions.id", "bot_definitions.product_id"],
            name="fk_bot_provisioning_jobs_definition_product",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["selected_release_id", "bot_definition_id"],
            ["bot_definition_releases.id", "bot_definition_releases.definition_id"],
            name="fk_bot_provisioning_jobs_release_definition",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "attempt_count >= 0",
            name="ck_bot_provisioning_jobs_attempt_count",
        ),
        CheckConstraint(
            "state IN ('PENDING','RUNNING','SUCCEEDED','FAILED','CANCELLED')",
            name="ck_bot_provisioning_jobs_state",
        ),
        Index(
            "ix_bot_provisioning_jobs_entitlement_state",
            "rental_entitlement_id",
            "state",
        ),
        Index(
            "ix_bot_provisioning_jobs_state_created",
            "state",
            "created_at",
        ),
        Index(
            "ux_bot_provisioning_jobs_one_active_per_entitlement",
            "rental_entitlement_id",
            unique=True,
            postgresql_where=text("state IN ('PENDING','RUNNING')"),
            sqlite_where=text("state IN ('PENDING','RUNNING')"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_reference: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    rental_entitlement_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="RESTRICT"), nullable=False
    )
    plan_id: Mapped[int] = mapped_column(
        ForeignKey("product_plans.id", ondelete="RESTRICT"), nullable=False
    )
    offer_id: Mapped[int] = mapped_column(
        ForeignKey("product_offers.id", ondelete="RESTRICT"), nullable=False
    )
    bot_definition_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    selected_release_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    selected_release_version: Mapped[str] = mapped_column(String(64), nullable=False)
    bot_instance_id: Mapped[int | None] = mapped_column(
        ForeignKey("bot_instances.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    state: Mapped[BotProvisioningJobState] = mapped_column(
        Enum(BotProvisioningJobState, name="bot_provisioning_job_state"),
        nullable=False,
        default=BotProvisioningJobState.PENDING,
        server_default="PENDING",
        index=True,
    )
    attempt_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    last_error_code: Mapped[str | None] = mapped_column(String(40), nullable=True)
    requested_by_admin_id: Mapped[int] = mapped_column(
        ForeignKey("admin_users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
