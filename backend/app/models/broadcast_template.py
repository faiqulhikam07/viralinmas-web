import enum
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Enum,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class BroadcastMediaType(str, enum.Enum):
    TEXT = "text"
    PHOTO = "photo"
    VIDEO = "video"


class BroadcastTemplate(Base):
    __tablename__ = "broadcast_templates"

    __table_args__ = (
        CheckConstraint(
            """
            (
                button_text IS NULL
                AND button_url IS NULL
            )
            OR
            (
                button_text IS NOT NULL
                AND button_url IS NOT NULL
            )
            """,
            name="ck_broadcast_template_button_pair",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True,
    )

    media_type: Mapped[BroadcastMediaType] = mapped_column(
        Enum(
            BroadcastMediaType,
            name="broadcast_media_type",
        ),
        nullable=False,
        default=BroadcastMediaType.TEXT,
    )

    file_id: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    caption: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    button_text: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    button_url: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    legacy_created_by: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
