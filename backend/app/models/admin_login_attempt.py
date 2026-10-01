from datetime import datetime

from sqlalchemy import DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class AdminLoginAttempt(Base):
    __tablename__ = "admin_login_attempts"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    identifier: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True,
    )

    attempt_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        index=True,
    )

    success: Mapped[bool] = mapped_column(
        nullable=False,
        default=False,
    )