from datetime import datetime, timezone
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import AdminSession, AdminUser, AuditLog
from app.schemas.dashboard import DashboardSummary
from app.services.bot_registry_service import monitoring_summary

def get_dashboard_summary(db: Session) -> DashboardSummary:
    now=datetime.now(timezone.utc)
    return DashboardSummary(
        bots=monitoring_summary(db),
        admins_total=db.scalar(select(func.count()).select_from(AdminUser)) or 0,
        admins_active=db.scalar(select(func.count()).select_from(AdminUser).where(AdminUser.is_active.is_(True))) or 0,
        sessions_active=db.scalar(select(func.count()).select_from(AdminSession).where(AdminSession.revoked_at.is_(None),AdminSession.expires_at>now)) or 0,
        audit_logs_total=db.scalar(select(func.count()).select_from(AuditLog)) or 0,
    )