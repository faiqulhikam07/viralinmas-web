from sqlalchemy import select
from sqlalchemy.orm import Session
from datetime import datetime, timezone
from datetime import datetime, timedelta, timezone
from app.core.config import settings

from app.models import BotRegistry, BotStatus, BotType
from app.schemas.bot_registry import BotMonitoringSummary, BotRegistryCreate, BotRegistryUpdate


def list_bots(db: Session) -> list[BotRegistry]:
    return list(
        db.scalars(
            select(BotRegistry).order_by(BotRegistry.id.asc())
        ).all()
    )


def create_bot(
    db: Session,
    payload: BotRegistryCreate,
) -> BotRegistry:
    bot = BotRegistry(
        bot_key=payload.bot_key.strip(),
        name=payload.name.strip(),
        bot_type=BotType(payload.bot_type),
        telegram_bot_id=payload.telegram_bot_id,
        username=payload.username,
        status=BotStatus.UNKNOWN,
        is_active=True,
    )

    db.add(bot)
    db.commit()
    db.refresh(bot)

    return bot

def update_bot(db: Session, bot: BotRegistry, payload: BotRegistryUpdate) -> BotRegistry:
    data = payload.model_dump(exclude_unset=True)

    for field, value in data.items():
        if isinstance(value, str):
            value = value.strip()
        setattr(bot, field, value)

    db.commit()
    db.refresh(bot)
    return bot

def heartbeat_bot(db: Session, bot: BotRegistry, status: BotStatus) -> BotRegistry:
    bot.status=status
    bot.last_seen_at=datetime.now(timezone.utc)
    db.commit(); db.refresh(bot)
    return bot

def effective_bot_status(bot: BotRegistry) -> BotStatus:
    if bot.last_seen_at is None: return BotStatus.UNKNOWN
    limit=datetime.now(timezone.utc)-timedelta(seconds=settings.bot_offline_after_seconds)
    if bot.last_seen_at < limit: return BotStatus.OFFLINE
    return bot.status

def monitoring_summary(db: Session) -> BotMonitoringSummary:
    bots=list_bots(db); statuses=[effective_bot_status(b) for b in bots]
    return BotMonitoringSummary(
        total=len(bots),
        online=statuses.count(BotStatus.ONLINE),
        offline=statuses.count(BotStatus.OFFLINE),
        degraded=statuses.count(BotStatus.DEGRADED),
        unknown=statuses.count(BotStatus.UNKNOWN),
        active=sum(b.is_active for b in bots),
        inactive=sum(not b.is_active for b in bots),
    )