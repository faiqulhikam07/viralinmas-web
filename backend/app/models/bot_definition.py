from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class BotDefinition(Base):
    """Software template that may back future customer BotInstances.

    This is deliberately separate from the operational ``bot_registry`` and
    from any customer instance, token, process, or heartbeat state. Product
    supplies the commercial name/slug; ``key`` is the immutable software
    identity used by the rental platform.
    """

    __tablename__ = "bot_definitions"
    __table_args__ = (
        UniqueConstraint("key"),
        UniqueConstraint("product_id", name="uq_bot_definitions_product"),
        UniqueConstraint(
            "id",
            "product_id",
            name="uq_bot_definitions_id_product",
        ),
        Index("ix_bot_definitions_key", "key"),
        Index("ix_bot_definitions_product_id", "product_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String(100), nullable=False)
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="RESTRICT"),
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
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


class BotDefinitionRelease(Base):
    """Immutable release identity plus non-secret runtime metadata.

    V1 stores only version identity, current/active lifecycle flags, and a
    constrained metadata document. It intentionally has no artifact URL,
    image, server path, credential, token, or deployment strategy fields.
    """

    __tablename__ = "bot_definition_releases"
    __table_args__ = (
        UniqueConstraint(
            "id",
            "definition_id",
            name="uq_bot_definition_releases_id_definition",
        ),
        UniqueConstraint(
            "definition_id",
            "version",
            name="uq_bot_definition_releases_definition_version",
        ),
        Index(
            "ux_bot_definition_releases_one_current",
            "definition_id",
            unique=True,
            postgresql_where=text("is_current = true"),
            sqlite_where=text("is_current = 1"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    definition_id: Mapped[int] = mapped_column(
        ForeignKey("bot_definitions.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    version: Mapped[str] = mapped_column(String(64), nullable=False)
    runtime_metadata: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    is_current: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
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
