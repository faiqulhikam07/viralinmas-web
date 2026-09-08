from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    func,
)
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