from datetime import (
    datetime,
    timedelta,
    timezone,
)
from typing import Any

from sqlalchemy import (
    or_,
    select,
)
from sqlalchemy.orm import Session

from app.models import TelegramAction


MAX_TELEGRAM_ACTION_ATTEMPTS = 3

DEFAULT_STALE_SECONDS = 120


class TelegramActionNotFoundError(
    Exception
):
    pass


class InvalidTelegramActionTransitionError(
    Exception
):
    pass


def claim_next_planned_action(
    db: Session,
    *,
    worker_name: str,
    bot_key: str | None = None,
    action_type: str | None = None,
) -> TelegramAction | None:
    now = datetime.now(
        timezone.utc
    )

    query = (
        select(TelegramAction)
        .where(
            TelegramAction.status
            == "planned",

            TelegramAction.attempt_count
            < MAX_TELEGRAM_ACTION_ATTEMPTS,

            or_(
                TelegramAction.next_attempt_at
                .is_(None),

                TelegramAction.next_attempt_at
                <= now,
            ),
        )
    )

    if bot_key is not None:
        query = query.where(
            TelegramAction.bot_key
            == bot_key
        )

    if action_type is not None:
        query = query.where(
            TelegramAction.action_type
            == action_type
        )

    query = (
        query
        .order_by(
            TelegramAction.id.asc()
        )
        .with_for_update(
            skip_locked=True
        )
        .limit(1)
    )

    action = db.scalar(
        query
    )

    if action is None:
        return None

    action.status = "processing"

    action.attempt_count += 1

    action.last_error = None

    action.processed_at = None

    action.locked_by = (
        worker_name
    )

    action.locked_at = now

    action.next_attempt_at = None

    current_payload = dict(
        action.payload or {}
    )

    current_payload[
        "last_claimed_by"
    ] = worker_name

    current_payload[
        "last_claimed_at"
    ] = now.isoformat()

    action.payload = (
        current_payload
    )

    db.flush()

    return action


def complete_processing_action(
    db: Session,
    *,
    action_id: int,
    worker_name: str,
    result: dict[str, Any] | None = None,
) -> TelegramAction:
    action = db.scalar(
        select(TelegramAction)
        .where(
            TelegramAction.id
            == action_id
        )
        .with_for_update()
    )

    if action is None:
        raise TelegramActionNotFoundError()

    if (
        action.status
        != "processing"
    ):
        raise InvalidTelegramActionTransitionError(
            "Hanya action processing "
            "yang dapat diselesaikan."
        )

    now = datetime.now(
        timezone.utc
    )

    final_result = dict(
        result or {}
    )

    final_result[
        "worker"
    ] = worker_name

    final_result[
        "completed_at"
    ] = now.isoformat()

    action.status = "completed"

    action.last_error = None

    action.result = (
        final_result
    )

    action.processed_at = now

    action.locked_by = None
    action.locked_at = None

    action.next_attempt_at = None

    db.flush()

    return action


def fail_processing_action(
    db: Session,
    *,
    action_id: int,
    worker_name: str,
    error_message: str,
    result: dict[str, Any] | None = None,
) -> TelegramAction:
    action = db.scalar(
        select(TelegramAction)
        .where(
            TelegramAction.id
            == action_id
        )
        .with_for_update()
    )

    if action is None:
        raise TelegramActionNotFoundError()

    if (
        action.status
        != "processing"
    ):
        raise InvalidTelegramActionTransitionError(
            "Hanya action processing "
            "yang dapat dijadikan failed."
        )

    now = datetime.now(
        timezone.utc
    )

    final_result = dict(
        result or {}
    )

    final_result[
        "worker"
    ] = worker_name

    final_result[
        "failed_at"
    ] = now.isoformat()

    final_result[
        "error"
    ] = error_message

    final_result[
        "attempt_count"
    ] = action.attempt_count

    final_result[
        "retry_limit_reached"
    ] = (
        action.attempt_count
        >= MAX_TELEGRAM_ACTION_ATTEMPTS
    )

    action.status = "failed"

    action.last_error = (
        error_message
    )

    action.result = (
        final_result
    )

    action.processed_at = now

    action.locked_by = None
    action.locked_at = None

    action.next_attempt_at = None

    db.flush()

    return action


PAYMENT_TRANSACTION_ACTION_TYPES = {
    "payment_transaction_approve",
    "payment_transaction_reject",
}

AMBIGUOUS_DELIVERY_ACTION_TYPES = PAYMENT_TRANSACTION_ACTION_TYPES | {
    "payment_support_reply",
    "payment_support_close",
    "membership_restore",
    "membership_revoke",
}


def ensure_failed_action_retry_is_safe(
    action: TelegramAction,
) -> None:
    if action.action_type not in AMBIGUOUS_DELIVERY_ACTION_TYPES:
        return

    payload = dict(action.payload or {})
    result = dict(action.result or {})

    ambiguous_result = result.get("ambiguous_delivery") is True
    ambiguous_payload = (
        bool(payload.get("delivery_started_at"))
        and not payload.get("delivery_checkpoint")
    )

    if ambiguous_result or ambiguous_payload:
        raise InvalidTelegramActionTransitionError(
            "Telegram action memiliki ambiguous Telegram delivery. "
            "Generic retry diblokir; gunakan manual recovery."
        )


def retry_failed_action(
    db: Session,
    *,
    action_id: int,
    retried_by: int,
    reason: str,
) -> tuple[
    TelegramAction,
    str | None,
]:
    action = db.scalar(
        select(TelegramAction)
        .where(
            TelegramAction.id
            == action_id
        )
        .with_for_update()
    )

    if action is None:
        raise TelegramActionNotFoundError()

    if (
        action.status
        != "failed"
    ):
        raise InvalidTelegramActionTransitionError(
            "Hanya Telegram action "
            "berstatus failed yang "
            "dapat di-retry."
        )

    ensure_failed_action_retry_is_safe(
        action
    )

    if (
        action.attempt_count
        >= MAX_TELEGRAM_ACTION_ATTEMPTS
    ):
        raise InvalidTelegramActionTransitionError(
            "Retry limit tercapai. "
            "Action sudah mencapai "
            f"{MAX_TELEGRAM_ACTION_ATTEMPTS} "
            "attempt."
        )

    now = datetime.now(
        timezone.utc
    )

    previous_error = (
        action.last_error
    )

    previous_result = (
        action.result
    )

    current_payload = dict(
        action.payload or {}
    )

    retry_history = list(
        current_payload.get(
            "retry_history",
            [],
        )
    )

    retry_history.append(
        {
            "retried_at": (
                now.isoformat()
            ),

            "retried_by": (
                retried_by
            ),

            "reason": (
                reason.strip()
            ),

            "previous_error": (
                previous_error
            ),

            "previous_result": (
                previous_result
            ),

            "attempt_count_before_retry": (
                action.attempt_count
            ),
        }
    )

    current_payload[
        "retry_history"
    ] = retry_history[-20:]

    action.payload = (
        current_payload
    )

    action.status = "planned"

    action.last_error = None

    action.result = None

    action.processed_at = None

    action.locked_by = None
    action.locked_at = None

    action.next_attempt_at = None

    db.flush()

    return (
        action,
        previous_error,
    )


def recover_stale_processing_actions(
    db: Session,
    *,
    worker_name: str,
    stale_after_seconds: int = (
        DEFAULT_STALE_SECONDS
    ),
    bot_key: str | None = None,
    action_type: str | None = None,
    limit: int = 100,
) -> list[TelegramAction]:
    now = datetime.now(
        timezone.utc
    )

    cutoff = (
        now
        - timedelta(
            seconds=(
                stale_after_seconds
            )
        )
    )

    query = (
        select(TelegramAction)
        .where(
            TelegramAction.status
            == "processing",

            TelegramAction.locked_at
            .is_not(None),

            TelegramAction.locked_at
            <= cutoff,
        )
    )

    if bot_key is not None:
        query = query.where(
            TelegramAction.bot_key
            == bot_key
        )

    if action_type is not None:
        query = query.where(
            TelegramAction.action_type
            == action_type
        )

    query = (
        query
        .order_by(
            TelegramAction.locked_at.asc()
        )
        .with_for_update(
            skip_locked=True
        )
        .limit(
            limit
        )
    )

    actions = list(
        db.scalars(
            query
        ).all()
    )

    for action in actions:
        previous_worker = (
            action.locked_by
        )

        previous_locked_at = (
            action.locked_at
        )

        current_payload = dict(
            action.payload or {}
        )

        recovery_history = list(
            current_payload.get(
                "stale_recovery_history",
                [],
            )
        )

        recovery_history.append(
            {
                "recovered_at": (
                    now.isoformat()
                ),

                "recovered_by": (
                    worker_name
                ),

                "previous_worker": (
                    previous_worker
                ),

                "previous_locked_at": (
                    previous_locked_at.isoformat()
                    if previous_locked_at
                    else None
                ),

                "attempt_count": (
                    action.attempt_count
                ),
            }
        )

        current_payload[
            "stale_recovery_history"
        ] = recovery_history[-20:]

        action.payload = (
            current_payload
        )

        action.locked_by = None
        action.locked_at = None

        if (
            action.attempt_count
            >= MAX_TELEGRAM_ACTION_ATTEMPTS
        ):
            action.status = (
                "failed"
            )

            action.last_error = (
                "Stale worker lock recovered, "
                "tetapi retry limit telah tercapai."
            )

            action.result = {
                "success": False,
                "stale_recovery": True,
                "retry_limit_reached": True,
                "telegram_api_called": False,
                "recovered_by": (
                    worker_name
                ),
            }

            action.processed_at = (
                now
            )

            action.next_attempt_at = None

        else:
            action.status = (
                "planned"
            )

            action.last_error = (
                "Recovered from stale "
                "processing lock."
            )

            action.result = None

            action.processed_at = None

            action.next_attempt_at = None

    db.flush()

    return actions
