from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import TelegramAction


VALID_MEMBERSHIP_ACTIONS = {
    "revoke",
    "restore",
}


class InvalidTelegramActionError(Exception):
    pass


def get_telegram_action_by_idempotency_key(
    db: Session,
    idempotency_key: str,
) -> TelegramAction | None:
    return db.scalar(
        select(TelegramAction)
        .where(
            TelegramAction.idempotency_key
            == idempotency_key
        )
        .limit(1)
    )


def enqueue_telegram_action(
    db: Session,
    *,
    action_type: str,
    bot_key: str,
    user_id: int,
    idempotency_key: str,
    chat_id: int | None = None,
    package_id: int | None = None,
    membership_action: str | None = None,
    payload: dict[str, Any] | None = None,
    created_by: int | None = None,
) -> TelegramAction:
    clean_action_type = action_type.strip()
    clean_bot_key = bot_key.strip()
    clean_idempotency_key = idempotency_key.strip()

    if not clean_action_type:
        raise InvalidTelegramActionError(
            "action_type wajib diisi."
        )

    if not clean_bot_key:
        raise InvalidTelegramActionError(
            "bot_key wajib diisi."
        )

    if not clean_idempotency_key:
        raise InvalidTelegramActionError(
            "idempotency_key wajib diisi."
        )

    if (
        membership_action is not None
        and membership_action
        not in VALID_MEMBERSHIP_ACTIONS
    ):
        raise InvalidTelegramActionError(
            "membership_action harus "
            "'revoke', 'restore', atau null."
        )

    existing = (
        get_telegram_action_by_idempotency_key(
            db,
            clean_idempotency_key,
        )
    )

    if existing is not None:
        return existing

    action = TelegramAction(
        action_type=clean_action_type,
        bot_key=clean_bot_key,
        user_id=user_id,
        chat_id=chat_id,
        package_id=package_id,
        membership_action=membership_action,
        status="planned",
        attempt_count=0,
        last_error=None,
        idempotency_key=(
            clean_idempotency_key
        ),
        payload=payload or {},
        result=None,
        created_by=created_by,
        processed_at=None,
    )

    db.add(action)
    db.flush()

    return action


def enqueue_membership_action(
    db: Session,
    *,
    membership_action: str,
    bot_key: str,
    user_id: int,
    package_id: int,
    chat_id: int | None,
    idempotency_key: str,
    created_by: int | None,
    payload: dict[str, Any] | None = None,
) -> TelegramAction:
    if (
        membership_action
        not in VALID_MEMBERSHIP_ACTIONS
    ):
        raise InvalidTelegramActionError(
            "Membership action tidak valid."
        )

    action_type = (
        f"membership_{membership_action}"
    )

    return enqueue_telegram_action(
        db=db,
        action_type=action_type,
        bot_key=bot_key,
        user_id=user_id,
        chat_id=chat_id,
        package_id=package_id,
        membership_action=(
            membership_action
        ),
        idempotency_key=(
            idempotency_key
        ),
        created_by=created_by,
        payload=payload,
    )