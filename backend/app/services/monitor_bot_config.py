"""Monitor Bot V1 operator configuration (MON-001).

Fail-closed mapping between Telegram operator IDs and internal AdminUser
identities. Only VARIABLE NAMES are documented here; values live in the
environment and never in docs/tests (tests use dummy values).
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.admin_user import AdminRole, AdminUser


VALID_NOTIFY_SEVERITIES = frozenset({"INFO", "WARNING", "CRITICAL"})


@dataclass(frozen=True)
class MonitorBotOperator:
    telegram_user_id: int
    admin_username: str


@dataclass(frozen=True)
class MonitorBotConfig:
    operators: tuple[MonitorBotOperator, ...]
    poll_interval_seconds: float
    poll_timeout_seconds: float
    notify_enabled: bool
    notify_severities: frozenset[str]
    page_size: int

    def chat_ids(self) -> list[int]:
        return [op.telegram_user_id for op in self.operators]


def parse_allowed_operators(raw: str) -> tuple[MonitorBotOperator, ...]:
    """Parse ``MONITOR_BOT_ALLOWED_OPERATORS``.

    Format: ``"telegram_id:admin_username,telegram_id:admin_username"``.
    Empty/invalid input raises ValueError (fail closed — the runner
    refuses to start instead of guessing).
    """
    if not raw or not raw.strip():
        raise ValueError("MONITOR_BOT_ALLOWED_OPERATORS is not configured.")
    operators: list[MonitorBotOperator] = []
    seen_ids: set[int] = set()
    for chunk in raw.split(","):
        part = chunk.strip()
        if not part:
            raise ValueError("Empty entry in MONITOR_BOT_ALLOWED_OPERATORS.")
        telegram_raw, sep, username_raw = part.partition(":")
        username = username_raw.strip()
        try:
            telegram_id = int(telegram_raw.strip())
        except ValueError as exc:
            raise ValueError(
                f"Invalid telegram id in MONITOR_BOT_ALLOWED_OPERATORS: {telegram_raw!r}."
            ) from exc
        if not sep or telegram_id <= 0 or not username:
            raise ValueError(
                "Each entry must be telegram_id:admin_username with positive id."
            )
        if telegram_id in seen_ids:
            raise ValueError(f"Duplicate telegram id: {telegram_id}.")
        seen_ids.add(telegram_id)
        operators.append(
            MonitorBotOperator(
                telegram_user_id=telegram_id,
                admin_username=username,
            )
        )
    return tuple(operators)


def parse_notify_severities(raw: str) -> frozenset[str]:
    items = {item.strip().upper() for item in raw.split(",") if item.strip()}
    if not items or not items <= VALID_NOTIFY_SEVERITIES:
        raise ValueError(
            "MONITOR_BOT_NOTIFY_SEVERITIES must be a subset of INFO,WARNING,CRITICAL."
        )
    return frozenset(items)


def build_monitor_config(settings_obj) -> MonitorBotConfig:
    """Validate raw settings into a runnable config (fail fast, no secrets in errors)."""
    token = settings_obj.monitor_bot_token
    token_value = token.get_secret_value() if token is not None else ""
    if not token_value or not token_value.strip():
        raise ValueError("MONITOR_BOT_TOKEN is not configured.")
    operators = parse_allowed_operators(
        settings_obj.monitor_bot_allowed_operators or ""
    )
    poll_interval = float(settings_obj.monitor_bot_poll_interval_seconds)
    poll_timeout = float(settings_obj.monitor_bot_poll_timeout_seconds)
    if not poll_interval > 0:
        raise ValueError("MONITOR_BOT_POLL_INTERVAL_SECONDS must be > 0.")
    if not 0 < poll_timeout <= 60:
        raise ValueError("MONITOR_BOT_POLL_TIMEOUT_SECONDS must be within (0, 60].")
    page_size = int(settings_obj.monitor_bot_page_size)
    if not 1 <= page_size <= 50:
        raise ValueError("MONITOR_BOT_PAGE_SIZE must be within [1, 50].")
    return MonitorBotConfig(
        operators=operators,
        poll_interval_seconds=poll_interval,
        poll_timeout_seconds=poll_timeout,
        notify_enabled=bool(settings_obj.monitor_bot_notify_enabled),
        notify_severities=parse_notify_severities(
            settings_obj.monitor_bot_notify_severities or ""
        ),
        page_size=page_size,
    )


def operator_for_telegram_id(
    config: MonitorBotConfig, telegram_user_id: int | None
) -> MonitorBotOperator | None:
    if telegram_user_id is None:
        return None
    for operator in config.operators:
        if operator.telegram_user_id == telegram_user_id:
            return operator
    return None


def resolve_admin_user(db: Session, operator: MonitorBotOperator) -> AdminUser | None:
    """Map an operator to a valid internal AdminUser (active OWNER/ADMIN only).

    Telegram usernames are never trusted as actors; only the configured
    username -> AdminUser row is used for audit attribution.
    """
    admin = db.scalar(
        select(AdminUser).where(AdminUser.username == operator.admin_username)
    )
    if admin is None or not admin.is_active:
        return None
    if admin.role not in {AdminRole.OWNER, AdminRole.ADMIN}:
        return None
    return admin
