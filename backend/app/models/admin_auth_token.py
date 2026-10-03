from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class AdminAuthToken(Base):
    """Single-use hashed token for admin/owner identity lifecycle actions.

    Raw tokens are never persisted. ``purpose`` is intentionally a string
    contract so new lifecycle purposes can be added without a PostgreSQL enum
    migration. API/service code still validates exact purpose constants.
    """

    __tablename__ = "admin_auth_tokens"
    __table_args__ = (
        Index(
            "ix_admin_auth_tokens_admin_purpose",
            "admin_user_id",
            "purpose",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    admin_user_id: Mapped[int] = mapped_column(
        ForeignKey("admin_users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    purpose: Mapped[str] = mapped_column(String(40), nullable=False)
    token_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        unique=True,
        index=True,
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )
    used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


EMAIL_VERIFICATION_PURPOSE = "email_verification"
PASSWORD_RESET_PURPOSE = "password_reset"
ADMIN_APPROVAL_PURPOSE = "admin_approval"
ADMIN_INVITATION_PURPOSE = "admin_invitation"
