import enum
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class AdminPermissionName(str, enum.Enum):
    AUDIT_READ = "audit.read"
    BOTS_READ = "bots.read"
    CUSTOMERS_READ = "customers.read"
    DASHBOARD_READ = "dashboard.read"
    ANALYTICS_READ = "analytics.read"
    OPERATIONS_READ = "operations.read"
    PAYMENT_READ = "payment.read"
    COMMERCE_READ = "commerce.read"
    CATALOG_READ = "catalog.read"
    BOT_DEFINITIONS_READ = "bot_definitions.read"
    BOT_INSTANCES_READ = "bot_instances.read"
    SUPPORT_READ = "support.read"
    TRANSACTIONS_READ = "transactions.read"


BASELINE_ADMIN_PERMISSIONS: tuple[str, ...] = tuple(
    permission.value for permission in AdminPermissionName
)


class AdminPermission(Base):
    __tablename__ = "admin_permissions"
    __table_args__ = (
        UniqueConstraint(
            "admin_user_id",
            "permission",
            name="uq_admin_permissions_admin_permission",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )
    admin_user_id: Mapped[int] = mapped_column(
        ForeignKey("admin_users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    permission: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
