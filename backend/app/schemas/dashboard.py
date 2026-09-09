from pydantic import BaseModel
from app.schemas.bot_registry import BotMonitoringSummary

class DashboardSummary(BaseModel):
    bots: BotMonitoringSummary
    admins_total: int
    admins_active: int
    sessions_active: int
    audit_logs_total: int