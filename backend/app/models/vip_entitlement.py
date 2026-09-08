from datetime import datetime, timezone

from sqlalchemy import (
    and_,
    BigInteger,
    CheckConstraint,
    DateTime,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    func,
    or_,
)
from sqlalchemy.sql.elements import ColumnElement
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class VipEntitlement(Base):
    __tablename__ = "vip_entitlements"

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "package_id",
            name="uq_vip_entitlements_user_package",
        ),
        CheckConstraint(
            "status IN ('active', 'revoked')",
            name="ck_vip_entitlements_status",
        ),
        Index(
            "ix_vip_entitlements_user_status",
            "user_id",
            "status",
        ),
        Index(
            "ix_vip_entitlements_package_status",
            "package_id",
            "status",
        ),
        Index(
            "ix_vip_entitlements_expiry_queue",
            "status",
            "expires_at",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    user_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    package_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    source: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        server_default="transaction",
    )

    source_ref: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        server_default="active",
    )

    approved_by: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
    )

    note: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        server_default=func.now(),
    )

    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        server_default=func.now(),
    )


def active_entitlement_predicate(
    reference_time: datetime | None = None,
) -> ColumnElement[bool]:
    effective_time = (
        reference_time
        if reference_time is not None
        else func.now()
    )

    return and_(
        VipEntitlement.status == "active",
        or_(
            VipEntitlement.expires_at.is_(None),
            VipEntitlement.expires_at
            > effective_time,
        ),
    )


def entitlement_is_active(
    entitlement: VipEntitlement,
    reference_time: datetime | None = None,
) -> bool:
    return (
        entitlement.status == "active"
        and not entitlement_is_expired(
            entitlement,
            reference_time=reference_time,
        )
    )


def entitlement_is_expired(
    entitlement: VipEntitlement,
    reference_time: datetime | None = None,
) -> bool:
    effective_time = (
        reference_time
        if reference_time is not None
        else datetime.now(timezone.utc)
    )

    if effective_time.tzinfo is None:
        effective_time = effective_time.replace(
            tzinfo=timezone.utc
        )

    expires_at = entitlement.expires_at

    if (
        expires_at is not None
        and expires_at.tzinfo is None
    ):
        expires_at = expires_at.replace(
            tzinfo=timezone.utc
        )

    return (
        expires_at is not None
        and expires_at <= effective_time
    )
