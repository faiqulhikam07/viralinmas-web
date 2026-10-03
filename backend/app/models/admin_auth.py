import enum
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class AdminAuthState(str, enum.Enum):
    PENDING = "PENDING"
    INVITED = "INVITED"
    ACTIVE = "ACTIVE"


class AdminAuthChallengePurpose(str, enum.Enum):
    OWNER_EMAIL_VERIFY = "OWNER_EMAIL_VERIFY"
    ADMIN_APPROVAL = "ADMIN_APPROVAL"
    ADMIN_INVITE = "ADMIN_INVITE"
    PASSWORD_RESET = "PASSWORD_RESET"


class AdminAuthIdentity(Base):
    __tablename__ = "admin_auth_identities"
    __table_args__ = (
        UniqueConstraint("admin_user_id", name="uq_admin_auth_identities_admin_user"),
        UniqueConstraint("email", name="uq_admin_auth_identities_email"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    admin_user_id: Mapped[int] = mapped_column(
        ForeignKey("admin_users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    email: Mapped[str] = mapped_column(String(320), nullable=False, index=True)
    state: Mapped[str] = mapped_column(
        String(32), nullable=False, default=AdminAuthState.PENDING.value
    )
    email_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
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


class AdminAuthChallenge(Base):
    __tablename__ = "admin_auth_challenges"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    admin_user_id: Mapped[int] = mapped_column(
        ForeignKey("admin_users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    purpose: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    target_email: Mapped[str] = mapped_column(String(320), nullable=False)
    token_hash: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True, index=True
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    consumed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
