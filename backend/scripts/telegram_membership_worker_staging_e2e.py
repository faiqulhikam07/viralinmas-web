import os
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import engine
from app.models import TelegramAction

from app.services.telegram_api_client import (
    get_payment_telegram_client,
)

from app.services.telegram_executor import (
    LiveTelegramExecutor,
)

from app.services.telegram_membership_worker_service import (
    MEMBERSHIP_ACTION_TYPES,
)

from app.services.telegram_worker_service import (
    MAX_TELEGRAM_ACTION_ATTEMPTS,
    complete_processing_action,
    fail_processing_action,
)


EXPECTED_DB = "viralinmas_staging"
EXPECTED_ENV = "staging"
EXPECTED_TITLE = "VIRALINMAS STAGING E2E"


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
    if engine.url.database != EXPECTED_DB:
        raise SystemExit(
            "STOP: worker bukan di "
            "viralinmas_staging."
        )

    if settings.app_env != EXPECTED_ENV:
        raise SystemExit(
            "STOP: APP_ENV bukan staging."
        )

    if settings.telegram_live_execution is not True:
        raise SystemExit(
            "STOP: TELEGRAM_LIVE_EXECUTION "
            "harus true."
        )

    expected_bot_id = required_int(
        "TELEGRAM_STAGING_EXPECTED_BOT_ID"
    )

    allowed_chat_id = required_int(
        "TELEGRAM_STAGING_TEST_CHAT_ID"
    )

    allowed_user_id = required_int(
        "TELEGRAM_STAGING_TEST_USER_ID"
    )

    client = get_payment_telegram_client()

    me = client.get_me()

    if int(me["id"]) != expected_bot_id:
        raise SystemExit(
            "STOP: token bukan bot TEST "
            "yang di-allowlist."
        )

    chat = client.get_chat(
        chat_id=allowed_chat_id
    )

    if chat.get("title") != EXPECTED_TITLE:
        raise SystemExit(
            "STOP: target bukan group "
            "STAGING E2E."
        )

    bot_member = client.get_chat_member(
        chat_id=allowed_chat_id,
        user_id=expected_bot_id,
    )

    if bot_member.get("status") not in {
        "administrator",
        "creator",
    }:
        raise SystemExit(
            "STOP: bot TEST bukan admin."
        )

    if (
        bot_member.get("can_restrict_members")
        is not True
    ):
        raise SystemExit(
            "STOP: bot tidak punya hak "
            "restrict/ban."
        )

    with Session(engine) as db:
        actions = list(
            db.scalars(
                select(TelegramAction)
                .where(
                    TelegramAction.status
                    == "planned",

                    TelegramAction.bot_key
                    == "payment",

                    TelegramAction.action_type.in_(
                        MEMBERSHIP_ACTION_TYPES
                    ),

                    TelegramAction.user_id
                    == allowed_user_id,

                    TelegramAction.chat_id
                    == allowed_chat_id,

                    TelegramAction.attempt_count
                    < MAX_TELEGRAM_ACTION_ATTEMPTS,

                    TelegramAction.payload.contains(
                        {
                            "environment": "staging",
                            "execution_enabled": True,
                            "staging_e2e": True,
                        }
                    ),
                )
                .order_by(
                    TelegramAction.id.asc()
                )
                .with_for_update(
                    skip_locked=True
                )
                .limit(2)
            ).all()
        )

        if len(actions) == 0:
            raise SystemExit(
                "STOP: tidak ada staging E2E "
                "action planned."
            )

        if len(actions) != 1:
            raise SystemExit(
                "STOP: lebih dari satu staging "
                "E2E action planned."
            )

        action = actions[0]

        action.status = "processing"
        action.attempt_count += 1
        action.last_error = None
        action.processed_at = None
        action.locked_by = "staging-e2e-1"
        action.locked_at = datetime.now(
            timezone.utc
        )
        action.next_attempt_at = None

        payload = dict(
            action.payload or {}
        )

        payload["execution_mode"] = (
            "live_staging_e2e"
        )

        action.payload = payload

        action_id = action.id
        action_type = action.action_type

        db.commit()

    before = client.get_chat_member(
        chat_id=allowed_chat_id,
        user_id=allowed_user_id,
    )

    print("ACTION :", action_type)
    print(
        "BEFORE :",
        before.get("status"),
    )

    executor = LiveTelegramExecutor(
        client=client
    )

    api_called = False

    with Session(engine) as db:
        action = db.get(
            TelegramAction,
            action_id,
        )

        try:
            api_called = True

            if (
                action.action_type
                == "membership_revoke"
            ):
                result = (
                    executor.revoke_membership(
                        bot_key=action.bot_key,
                        user_id=action.user_id,
                        chat_id=action.chat_id,
                        package_id=action.package_id,
                        payload=dict(
                            action.payload or {}
                        ),
                    )
                )

            elif (
                action.action_type
                == "membership_restore"
            ):
                result = (
                    executor.restore_membership(
                        bot_key=action.bot_key,
                        user_id=action.user_id,
                        chat_id=action.chat_id,
                        package_id=action.package_id,
                        payload=dict(
                            action.payload or {}
                        ),
                    )
                )

            else:
                raise RuntimeError(
                    "Action type tidak didukung."
                )

            after = client.get_chat_member(
                chat_id=allowed_chat_id,
                user_id=allowed_user_id,
            )

            after_status = (
                after.get("status")
            )

            if (
                action.action_type
                == "membership_revoke"
                and after_status != "kicked"
            ):
                raise RuntimeError(
                    "Revoke API selesai tetapi "
                    "status user bukan kicked."
                )

            if (
                action.action_type
                == "membership_restore"
                and after_status == "kicked"
            ):
                raise RuntimeError(
                    "Restore API selesai tetapi "
                    "user masih kicked."
                )

            result_data = (
                result.to_dict()
            )

            result_data[
                "telegram_status_before"
            ] = before.get("status")

            result_data[
                "telegram_status_after"
            ] = after_status

            complete_processing_action(
                db=db,
                action_id=action_id,
                worker_name="staging-e2e-1",
                result=result_data,
            )

            db.commit()

            print(
                "AFTER  :",
                after_status,
            )
            print("RESULT : COMPLETED")
            print("API    : CALLED")

        except Exception as exc:
            db.rollback()

            with Session(engine) as fail_db:
                fail_processing_action(
                    db=fail_db,
                    action_id=action_id,
                    worker_name=(
                        "staging-e2e-1"
                    ),
                    error_message=str(exc),
                    result={
                        "success": False,
                        "execution_mode": (
                            "live_staging_e2e"
                        ),
                        "telegram_api_called": (
                            api_called
                        ),
                    },
                )

                fail_db.commit()

            print("RESULT : FAILED")
            print("ERROR  :", str(exc))

            raise


if __name__ == "__main__":
    main()