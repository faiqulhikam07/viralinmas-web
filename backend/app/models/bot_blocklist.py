from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
)

from app.models.base import Base


class BotBlocklist(Base):
    __tablename__ = "bot_blocklist"

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            name="uq_bot_blocklist_user_id",
        ),
        CheckConstraint(
            """
            (
                is_blocked = TRUE
                AND blocked_at IS NOT NULL
                AND unblocked_at IS NULL
            )
            OR
            (
                is_blocked = FALSE
                AND blocked_at IS NOT NULL
                AND unblocked_at IS NOT NULL
            )
            """,
            name="ck_bot_blocklist_state",
        ),
        Index(
            "ix_bot_blocklist_user_id",
            "user_id",
        ),
        Index(
            "ix_bot_blocklist_is_blocked",
            "is_blocked",
        ),
        Index(
            "ix_bot_blocklist_username_snapshot",
            "username_snapshot",
        ),
        Index(
            "ix_bot_blocklist_blocked_at",
            "blocked_at",
        ),
    )

    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=True,
    )

    user_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    username_snapshot: Mapped[
        str | None
    ] = mapped_column(
        String(100),
        nullable=True,
    )

    reason: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    is_blocked: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )

    blocked_by: Mapped[
        int | None
    ] = mapped_column(
        Integer,
        nullable=True,
    )

    blocked_at: Mapped[
        datetime
    ] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    unblocked_by: Mapped[
        int | None
    ] = mapped_column(
        Integer,
        nullable=True,
    )

    unblocked_at: Mapped[
        datetime | None
    ] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    source: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="payment",
        server_default="payment",
    )

    created_at: Mapped[
        datetime
    ] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    updated_at: Mapped[
        datetime
    ] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )