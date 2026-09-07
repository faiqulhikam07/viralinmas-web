from datetime import (
    datetime,
    timezone,
)

from sqlalchemy import (
    or_,
    select,
)
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import engine
from app.models import TelegramAction
from app.services.telegram_executor import (
    TelegramExecutionError,
    TelegramExecutionResult,
    TelegramExecutor,
)
from app.services.telegram_membership_worker_service import (
    MEMBERSHIP_ACTION_TYPES,
)
from app.services.telegram_worker_service import (
    MAX_TELEGRAM_ACTION_ATTEMPTS,
)


class ProductionMembershipWorkerSafetyError(
    Exception
):
    pass


def verify_production_worker_runtime() -> None:
    database_name = engine.url.database

    if not engine.url.drivername.startswith(
        "postgresql"
    ):
        raise ProductionMembershipWorkerSafetyError(
            "Target worker bukan PostgreSQL."
        )

    if settings.app_env != "production":
        raise ProductionMembershipWorkerSafetyError(
            "APP_ENV harus production."
        )

    expected_database = (
        settings
        .payment_import_production_database
        .strip()
    )

    if not expected_database:
        raise ProductionMembershipWorkerSafetyError(
            "Database production belum "
            "dikonfigurasi."
        )

    if database_name != expected_database:
        raise ProductionMembershipWorkerSafetyError(
            "Worker tidak terhubung ke exact "
            "production database."
        )

    if (
        settings.telegram_live_execution
        is not True
    ):
        raise ProductionMembershipWorkerSafetyError(
            "TELEGRAM_LIVE_EXECUTION "
            "harus true."
        )

    if (
        settings
        .telegram_membership_execution_enabled
        is not True
    ):
        raise ProductionMembershipWorkerSafetyError(
            "TELEGRAM_MEMBERSHIP_EXECUTION_ENABLED "
            "harus true."
        )

    if (
        settings.telegram_payment_bot_token
        is None
    ):
        raise ProductionMembershipWorkerSafetyError(
            "Telegram payment bot token "
            "belum tersedia."
        )

    if (
        settings.telegram_payment_expected_bot_id
        <= 0
    ):
        raise ProductionMembershipWorkerSafetyError(
            "TELEGRAM_PAYMENT_EXPECTED_BOT_ID "
            "belum valid."
        )


def claim_next_production_membership_action(
    db: Session,
    *,
    worker_name: str,
) -> TelegramAction | None:
    now = datetime.now(
        timezone.utc
    )

    action = db.scalar(
        select(TelegramAction)
        .where(
            TelegramAction.status
            == "planned",

            TelegramAction.bot_key
            == "payment",

            TelegramAction.action_type.in_(
                MEMBERSHIP_ACTION_TYPES
            ),

            TelegramAction.attempt_count
            < MAX_TELEGRAM_ACTION_ATTEMPTS,

            or_(
                TelegramAction.next_attempt_at
                .is_(None),

                TelegramAction.next_attempt_at
                <= now,
            ),

            TelegramAction.payload.contains(
                {
                    "environment": "production",
                    "execution_enabled": True,
                }
            ),
        )
        .order_by(
            TelegramAction.id.asc()
        )
        .with_for_update(
            skip_locked=True
        )
        .limit(1)
    )

    if action is None:
        return None

    action.status = "processing"
    action.attempt_count += 1
    action.last_error = None
    action.processed_at = None
    action.locked_by = worker_name
    action.locked_at = now
    action.next_attempt_at = None

    payload = dict(
        action.payload or {}
    )

    payload[
        "last_claimed_by"
    ] = worker_name

    payload[
        "last_claimed_at"
    ] = now.isoformat()

    payload[
        "execution_mode"
    ] = "live_production"

    action.payload = payload

    db.flush()

    return action


def validate_production_membership_action(
    action: TelegramAction,
) -> None:
    payload = dict(
        action.payload or {}
    )

    if action.bot_key != "payment":
        raise TelegramExecutionError(
            "Production worker hanya "
            "menerima bot payment."
        )

    if (
        action.action_type
        not in MEMBERSHIP_ACTION_TYPES
    ):
        raise TelegramExecutionError(
            "Action type bukan membership."
        )

    if (
        payload.get("environment")
        != "production"
    ):
        raise TelegramExecutionError(
            "Action bukan environment production."
        )

    if (
        payload.get("execution_enabled")
        is not True
    ):
        raise TelegramExecutionError(
            "execution_enabled harus true."
        )

    if action.package_id is None:
        raise TelegramExecutionError(
            "package_id tidak tersedia."
        )

    if action.chat_id is None:
        raise TelegramExecutionError(
            "chat_id tidak tersedia."
        )

    expected_membership_action = (
        "revoke"
        if action.action_type
        == "membership_revoke"
        else "restore"
    )

    if (
        action.membership_action
        != expected_membership_action
    ):
        raise TelegramExecutionError(
            "membership_action tidak cocok "
            "dengan action_type."
        )


def execute_production_membership_action(
    *,
    action: TelegramAction,
    executor: TelegramExecutor,
) -> TelegramExecutionResult:
    validate_production_membership_action(
        action
    )

    payload = dict(
        action.payload or {}
    )

    if (
        action.action_type
        == "membership_revoke"
    ):
        return executor.revoke_membership(
            bot_key=action.bot_key,
            user_id=action.user_id,
            chat_id=action.chat_id,
            package_id=action.package_id,
            payload=payload,
        )

    return executor.restore_membership(
        bot_key=action.bot_key,
        user_id=action.user_id,
        chat_id=action.chat_id,
        package_id=action.package_id,
        payload=payload,
    )
