from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
)

from app.models.base import Base


class BroadcastJob(Base):
    __tablename__ = "broadcast_jobs"

    __table_args__ = (
        CheckConstraint(
            "audience IN "
            "('all_users', 'active_members', "
            "'pending', 'package', 'channel_group')",
            name="ck_broadcast_jobs_audience",
        ),
        CheckConstraint(
            "status IN "
            "('planned', 'processing', "
            "'completed', 'failed', 'cancelled')",
            name="ck_broadcast_jobs_status",
        ),
        CheckConstraint(
            "target_count >= 0 "
            "AND sent_count >= 0 "
            "AND failed_count >= 0 "
            "AND skipped_count >= 0",
            name="ck_broadcast_jobs_counters",
        ),
        CheckConstraint(
            "(audience = 'package' "
            "AND audience_package_id IS NOT NULL) "
            "OR "
            "(audience != 'package' "
            "AND audience_package_id IS NULL)",
            name=(
                "ck_broadcast_jobs_"
                "package_id_consistency"
            ),
        ),
        UniqueConstraint(
            "idempotency_key",
            name=(
                "uq_broadcast_jobs_"
                "idempotency_key"
            ),
        ),
        Index(
            "ix_broadcast_jobs_status_created",
            "status",
            "created_at",
        ),
        Index(
            "ix_broadcast_jobs_execution_queue",
            "status",
            "execution_requested_at",
            "created_at",
        ),
    )

    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=True,
    )

    idempotency_key: Mapped[str] = (
        mapped_column(
            String(100),
            nullable=False,
        )
    )

    template_id: Mapped[int] = (
        mapped_column(
            Integer,
            nullable=False,
        )
    )

    audience: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    audience_package_id: Mapped[
        int | None
    ] = mapped_column(
        Integer,
        nullable=True,
    )

    target_fingerprint: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="planned",
        server_default="planned",
    )

    template_name: Mapped[str] = (
        mapped_column(
            String(255),
            nullable=False,
        )
    )

    media_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    file_id: Mapped[
        str | None
    ] = mapped_column(
        Text,
        nullable=True,
    )

    caption: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    button_text: Mapped[
        str | None
    ] = mapped_column(
        String(255),
        nullable=True,
    )

    button_url: Mapped[
        str | None
    ] = mapped_column(
        Text,
        nullable=True,
    )

    target_count: Mapped[int] = (
        mapped_column(
            Integer,
            nullable=False,
            default=0,
            server_default="0",
        )
    )

    sent_count: Mapped[int] = (
        mapped_column(
            Integer,
            nullable=False,
            default=0,
            server_default="0",
        )
    )

    failed_count: Mapped[int] = (
        mapped_column(
            Integer,
            nullable=False,
            default=0,
            server_default="0",
        )
    )

    skipped_count: Mapped[int] = (
        mapped_column(
            Integer,
            nullable=False,
            default=0,
            server_default="0",
        )
    )

    created_by: Mapped[
        int | None
    ] = mapped_column(
        Integer,
        nullable=True,
    )

    execution_requested_by: Mapped[
        int | None
    ] = mapped_column(
        Integer,
        nullable=True,
    )

    reason: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    created_at: Mapped[datetime] = (
        mapped_column(
            DateTime(timezone=True),
            nullable=False,
            server_default=func.now(),
        )
    )

    execution_requested_at: Mapped[
        datetime | None
    ] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    started_at: Mapped[
        datetime | None
    ] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    completed_at: Mapped[
        datetime | None
    ] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    cancelled_at: Mapped[
        datetime | None
    ] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )


class BroadcastJobRecipient(Base):
    __tablename__ = (
        "broadcast_job_recipients"
    )

    __table_args__ = (
        CheckConstraint(
            "status IN "
            "('planned', 'sending', "
            "'sent', 'failed', 'skipped')",
            name=(
                "ck_broadcast_job_"
                "recipients_status"
            ),
        ),
        CheckConstraint(
            "target_type IN ('user', 'chat')",
            name="ck_broadcast_job_recipients_target_type",
        ),
        CheckConstraint(
            "(target_type = 'user' AND user_id IS NOT NULL AND chat_id IS NULL) "
            "OR (target_type = 'chat' AND chat_id IS NOT NULL AND user_id IS NULL)",
            name="ck_broadcast_job_recipients_exactly_one_target",
        ),
        UniqueConstraint(
            "job_id",
            "user_id",
            name=(
                "uq_broadcast_job_"
                "recipient"
            ),
        ),
        UniqueConstraint(
            "job_id",
            "chat_id",
            name="uq_broadcast_job_recipient_chat",
        ),
        Index(
            "ix_broadcast_job_"
            "recipients_job_status",
            "job_id",
            "status",
        ),
        Index(
            "ix_broadcast_job_"
            "recipients_user",
            "user_id",
        ),
        Index(
            "ix_broadcast_job_recipients_chat",
            "chat_id",
        ),
    )

    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=True,
    )

    job_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    target_type: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        default="user",
        server_default="user",
    )

    user_id: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
    )

    chat_id: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
    )

    target_snapshot: Mapped[dict | None] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="planned",
        server_default="planned",
    )

    last_error: Mapped[
        str | None
    ] = mapped_column(
        Text,
        nullable=True,
    )

    sent_at: Mapped[
        datetime | None
    ] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = (
        mapped_column(
            DateTime(timezone=True),
            nullable=False,
            server_default=func.now(),
        )
    )
