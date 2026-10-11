"""Global WEB Commerce payment method switches; never Payment Bot settings."""
from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, Integer, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class CommerceManualMethodSettings(Base):
    __tablename__ = "commerce_manual_method_settings"
    __table_args__ = (CheckConstraint("id = 1", name="ck_commerce_manual_method_settings_singleton"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1, server_default=text("1"))
    qris_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    dana_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now(),
    )
