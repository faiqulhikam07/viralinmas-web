from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import TelegramAction
from app.services.telegram_executor import (
    TelegramExecutionError,
    TelegramExecutionResult,
    TelegramExecutor,
)
from app.services.telegram_worker_service import (
    MAX_TELEGRAM_ACTION_ATTEMPTS,
)


MEMBERSHIP_ACTION_TYPES = (
    "membership_revoke",
    "membership_restore",
)


class UnsupportedMembershipTelegramActionError(
    Exception
):
    pass


def claim_next_dry_run_membership_action(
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

            TelegramAction.payload.contains(
                {
                    "environment": (
                        "development"
                    ),

                    "execution_enabled": (
                        False
                    ),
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

    action.status = (
        "processing"
    )

    action.attempt_count += 1

    action.last_error = None

    action.processed_at = None

    action.locked_by = (
        worker_name
    )

    action.locked_at = (
        now
    )

    action.next_attempt_at = (
        None
    )

    current_payload = dict(
        action.payload or {}
    )

    current_payload[
        "last_claimed_by"
    ] = worker_name

    current_payload[
        "last_claimed_at"
    ] = now.isoformat()

    current_payload[
        "execution_mode"
    ] = "dry_run"

    action.payload = (
        current_payload
    )

    db.flush()

    return action


def execute_membership_telegram_action(
    *,
    action: TelegramAction,
    executor: TelegramExecutor,
) -> TelegramExecutionResult:
    payload = dict(
        action.payload or {}
    )

    if (
        payload.get(
            "environment"
        )
        != "development"
    ):
        raise TelegramExecutionError(
            "Action bukan environment development."
        )

    if (
        payload.get(
            "execution_enabled"
        )
        is not False
    ):
        raise TelegramExecutionError(
            "execution_enabled harus False "
            "untuk dry-run worker."
        )

    if (
        action.action_type
        == "membership_revoke"
    ):
        return (
            executor.revoke_membership(
                bot_key=(
                    action.bot_key
                ),

                user_id=(
                    action.user_id
                ),

                chat_id=(
                    action.chat_id
                ),

                package_id=(
                    action.package_id
                ),

                payload=payload,
            )
        )

    if (
        action.action_type
        == "membership_restore"
    ):
        return (
            executor.restore_membership(
                bot_key=(
                    action.bot_key
                ),

                user_id=(
                    action.user_id
                ),

                chat_id=(
                    action.chat_id
                ),

                package_id=(
                    action.package_id
                ),

                payload=payload,
            )
        )

    raise UnsupportedMembershipTelegramActionError(
        "Action type membership Telegram "
        "tidak didukung."
    )