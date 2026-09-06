from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
)

from app.models.base import Base


class TelegramAction(Base):
    __tablename__ = "telegram_actions"

    __table_args__ = (
        CheckConstraint(
            """
            status IN (
                'planned',
                'processing',
                'completed',
                'failed',
                'cancelled'
            )
            """,
            name="ck_telegram_actions_status",
        ),

        CheckConstraint(
            """
            membership_action IS NULL
            OR membership_action IN (
                'revoke',
                'restore'
            )
            """,
            name=(
                "ck_telegram_actions_membership_action"
            ),
        ),

        CheckConstraint(
            "attempt_count >= 0",
            name=(
                "ck_telegram_actions_attempt_count"
            ),
        ),

        UniqueConstraint(
            "idempotency_key",
            name=(
                "uq_telegram_actions_idempotency_key"
            ),
        ),

        Index(
            "ix_telegram_actions_status_created",
            "status",
            "created_at",
        ),

        Index(
            "ix_telegram_actions_bot_status",
            "bot_key",
            "status",
        ),

        Index(
            "ix_telegram_actions_user_package",
            "user_id",
            "package_id",
        ),

        Index(
            "ix_telegram_actions_membership_action",
            "membership_action",
            "created_at",
        ),

        Index(
            "ix_telegram_actions_claim",
            "status",
            "next_attempt_at",
            "id",
        ),
    )

    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=True,
    )

    action_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    bot_key: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    user_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    chat_id: Mapped[
        int | None
    ] = mapped_column(
        BigInteger,
        nullable=True,
    )

    package_id: Mapped[
        int | None
    ] = mapped_column(
        BigInteger,
        nullable=True,
    )

    membership_action: Mapped[
        str | None
    ] = mapped_column(
        String(20),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="planned",
        server_default="planned",
    )

    attempt_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )

    last_error: Mapped[
        str | None
    ] = mapped_column(
        Text,
        nullable=True,
    )

    idempotency_key: Mapped[
        str
    ] = mapped_column(
        String(255),
        nullable=False,
    )

    payload: Mapped[
        dict[str, Any]
    ] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text(
            "'{}'::jsonb"
        ),
    )

    result: Mapped[
        dict[str, Any] | None
    ] = mapped_column(
        JSONB,
        nullable=True,
    )

    created_by: Mapped[
        int | None
    ] = mapped_column(
        Integer,
        nullable=True,
    )

    created_at: Mapped[
        datetime
    ] = mapped_column(
        DateTime(
            timezone=True
        ),
        nullable=False,
        server_default=text(
            "CURRENT_TIMESTAMP"
        ),
    )

    processed_at: Mapped[
        datetime | None
    ] = mapped_column(
        DateTime(
            timezone=True
        ),
        nullable=True,
    )

    locked_by: Mapped[
        str | None
    ] = mapped_column(
        String(100),
        nullable=True,
    )

    locked_at: Mapped[
        datetime | None
    ] = mapped_column(
        DateTime(
            timezone=True
        ),
        nullable=True,
    )

    next_attempt_at: Mapped[
        datetime | None
    ] = mapped_column(
        DateTime(
            timezone=True
        ),
        nullable=True,
    )