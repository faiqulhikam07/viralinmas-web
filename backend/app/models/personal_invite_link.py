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


class PersonalInviteLink(Base):
    __tablename__ = "personal_invite_links"

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "package_id",
            name=(
                "uq_personal_invite_links_user_package"
            ),
        ),
        UniqueConstraint(
            "invite_link",
            name=(
                "uq_personal_invite_links_invite_link"
            ),
        ),
        CheckConstraint(
            """
            (
                is_retired = FALSE
                AND retired_at IS NULL
            )
            OR
            (
                is_retired = TRUE
            )
            """,
            name=(
                "ck_personal_invite_links_retired_state"
            ),
        ),
        Index(
            "ix_personal_invite_links_user_id",
            "user_id",
        ),
        Index(
            "ix_personal_invite_links_package_id",
            "package_id",
        ),
        Index(
            "ix_personal_invite_links_chat_id",
            "chat_id",
        ),
        Index(
            "ix_personal_invite_links_lookup",
            "user_id",
            "package_id",
            "is_retired",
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

    package_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    chat_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    invite_link: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    telegram_name: Mapped[
        str | None
    ] = mapped_column(
        String(100),
        nullable=True,
    )

    creates_join_request: Mapped[
        bool
    ] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text(
            "true"
        ),
    )

    is_retired: Mapped[
        bool
    ] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text(
            "false"
        ),
    )

    retired_reason: Mapped[
        str | None
    ] = mapped_column(
        Text,
        nullable=True,
    )

    retired_at: Mapped[
        datetime | None
    ] = mapped_column(
        DateTime(
            timezone=True
        ),
        nullable=True,
    )

    last_used_at: Mapped[
        datetime | None
    ] = mapped_column(
        DateTime(
            timezone=True
        ),
        nullable=True,
    )

    created_by: Mapped[
        int | None
    ] = mapped_column(
        Integer,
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
        DateTime(
            timezone=True
        ),
        nullable=False,
        server_default=func.now(),
    )

    updated_at: Mapped[
        datetime
    ] = mapped_column(
        DateTime(
            timezone=True
        ),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )