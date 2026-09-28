import enum
from datetime import datetime

from sqlalchemy import (
    Boolean,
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
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class BotInstanceOwnership(str, enum.Enum):
    CUSTOMER = "customer"
    INTERNAL = "internal"


class BotInstance(Base):
    __tablename__ = "bot_instances"
    __table_args__ = (
        UniqueConstraint("instance_key"),
        UniqueConstraint("rental_entitlement_id", name="uq_bot_instances_rental_entitlement"),
        UniqueConstraint("id", "definition_id", name="uq_bot_instances_id_definition"),
        Index("ix_bot_instances_instance_key", "instance_key"),
        ForeignKeyConstraint(
            ["rental_entitlement_id", "customer_id"],
            ["rental_entitlements.id", "rental_entitlements.customer_id"],
            name="fk_bot_instances_rental_entitlement_customer",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["release_id", "definition_id"],
            [
                "bot_definition_releases.id",
                "bot_definition_releases.definition_id",
            ],
            name="fk_bot_instances_release_definition",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "(ownership = 'customer' AND customer_id IS NOT NULL) OR "
            "(ownership = 'internal' AND customer_id IS NULL)",
            name="ck_bot_instances_ownership_customer",
        ),
        CheckConstraint(
            "(rental_entitlement_id IS NULL) OR (ownership = 'customer' AND customer_id IS NOT NULL)",
            name="ck_bot_instances_rental_requires_customer",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    instance_key: Mapped[str] = mapped_column(String(100), nullable=False)
    definition_id: Mapped[int] = mapped_column(
        ForeignKey("bot_definitions.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    release_id: Mapped[int | None] = mapped_column(
        Integer, nullable=True, index=True
    )
    rental_entitlement_id: Mapped[int | None] = mapped_column(
        ForeignKey("rental_entitlements.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    ownership: Mapped[BotInstanceOwnership] = mapped_column(
        Enum(
            BotInstanceOwnership,
            name="bot_instance_ownership",
            values_callable=lambda values: [item.value for item in values],
        ),
        nullable=False
    )
    customer_id: Mapped[int | None] = mapped_column(
        ForeignKey("customers.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class BotInstanceReleaseHistory(Base):
    """Append-only control-plane record of an explicit release selection."""

    __tablename__ = "bot_instance_release_history"
    __table_args__ = (
        CheckConstraint(
            "to_release_id IS NOT NULL",
            name="ck_bot_instance_release_history_target",
        ),
        ForeignKeyConstraint(
            ["bot_instance_id", "definition_id"],
            ["bot_instances.id", "bot_instances.definition_id"],
            name="fk_bot_instance_release_history_instance_definition",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["from_release_id", "definition_id"],
            [
                "bot_definition_releases.id",
                "bot_definition_releases.definition_id",
            ],
            name="fk_bot_instance_release_history_from_definition",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["to_release_id", "definition_id"],
            [
                "bot_definition_releases.id",
                "bot_definition_releases.definition_id",
            ],
            name="fk_bot_instance_release_history_to_definition",
            ondelete="RESTRICT",
        ),
        Index(
            "ix_bot_instance_release_history_instance_created",
            "bot_instance_id",
            "created_at",
            "id",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    bot_instance_id: Mapped[int] = mapped_column(Integer, nullable=False)
    definition_id: Mapped[int] = mapped_column(Integer, nullable=False)
    from_release_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    to_release_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    changed_by_admin_id: Mapped[int] = mapped_column(
        ForeignKey("admin_users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )