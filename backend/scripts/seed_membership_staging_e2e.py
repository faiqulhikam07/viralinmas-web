import argparse
import os
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import engine
from app.models import TelegramAction
from app.services.telegram_action_service import (
    enqueue_telegram_action,
)


EXPECTED_DB = "viralinmas_staging"
EXPECTED_ENV = "staging"


def required_int(name: str) -> int:
    raw = os.environ.get(name)

    if not raw:
        raise SystemExit(
            f"STOP: {name} belum tersedia."
        )

    try:
        return int(raw)
    except ValueError as exc:
        raise SystemExit(
            f"STOP: {name} bukan integer."
        ) from exc


def main() -> None:
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "action",
        choices=("revoke", "restore"),
    )

    args = parser.parse_args()

    if engine.url.database != EXPECTED_DB:
        raise SystemExit(
            "STOP: database bukan viralinmas_staging."
        )

    if settings.app_env != EXPECTED_ENV:
        raise SystemExit(
            "STOP: APP_ENV bukan staging."
        )

    if settings.telegram_live_execution is not False:
        raise SystemExit(
            "STOP: seed hanya boleh dibuat "
            "saat LIVE=false."
        )

    chat_id = required_int(
        "TELEGRAM_STAGING_TEST_CHAT_ID"
    )

    user_id = required_int(
        "TELEGRAM_STAGING_TEST_USER_ID"
    )

    with Session(engine) as db:
        existing = db.scalar(
            select(TelegramAction)
            .where(
                TelegramAction.status == "planned",
                TelegramAction.bot_key == "payment",
                TelegramAction.payload.contains(
                    {
                        "environment": "staging",
                        "staging_e2e": True,
                    }
                ),
            )
            .limit(1)
        )

        if existing is not None:
            raise SystemExit(
                "STOP: masih ada staging E2E "
                "action planned."
            )

        action = enqueue_telegram_action(
            db=db,
            action_type=(
                f"membership_{args.action}"
            ),
            bot_key="payment",
            user_id=user_id,
            chat_id=chat_id,
            package_id=None,
            membership_action=args.action,
            idempotency_key=(
                "staging-e2e:"
                f"{args.action}:"
                f"{uuid4()}"
            ),
            payload={
                "environment": "staging",
                "execution_enabled": True,
                "staging_e2e": True,
                "expected_group_title": (
                    "VIRALINMAS STAGING E2E"
                ),
            },
            created_by=None,
        )

        db.commit()

        print(
            "STAGING E2E ACTION:",
            action.action_type,
        )
        print("STATUS: planned")
        print("LIVE API: NOT CALLED")


if __name__ == "__main__":
    main()