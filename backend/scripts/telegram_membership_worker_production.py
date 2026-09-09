import argparse
import time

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
from app.services.telegram_membership_production_service import (
    claim_next_production_membership_action,
    execute_production_membership_action,
    validate_production_membership_action,
    verify_production_worker_runtime,
)
from app.services.telegram_worker_service import (
    complete_processing_action,
    fail_processing_action,
)


def parse_args():
    parser = argparse.ArgumentParser(
        description=(
            "VIRALINMAS production "
            "membership Telegram worker."
        )
    )

    parser.add_argument(
        "--worker-name",
        default="membership-production-1",
    )

    parser.add_argument(
        "--max-jobs",
        type=int,
        default=20,
    )

    parser.add_argument(
        "--delay",
        type=float,
        default=0.5,
    )

    parser.add_argument(
        "--execute-production",
        action="store_true",
        help=(
            "Explicit unlock untuk menjalankan "
            "production Telegram actions."
        ),
    )

    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if not args.execute_production:
        raise SystemExit(
            "STOP: --execute-production "
            "wajib diberikan."
        )

    if args.max_jobs <= 0:
        raise SystemExit(
            "STOP: --max-jobs harus > 0."
        )

    if args.delay < 0:
        raise SystemExit(
            "STOP: --delay tidak valid."
        )

    verify_production_worker_runtime()

    client = get_payment_telegram_client()

    me = client.get_me()

    actual_bot_id = int(
        me["id"]
    )

    expected_bot_id = (
        settings
        .telegram_payment_expected_bot_id
    )

    if actual_bot_id != expected_bot_id:
        raise SystemExit(
            "STOP: token Telegram bukan "
            "payment bot production yang "
            "di-allowlist."
        )

    executor = LiveTelegramExecutor(
        client=client
    )

    print("=" * 72)
    print(
        "VIRALINMAS PRODUCTION "
        "MEMBERSHIP WORKER"
    )
    print("=" * 72)
    print(
        "Database       :",
        engine.url.database,
    )
    print(
        "Environment    :",
        settings.app_env,
    )
    print(
        "Worker         :",
        args.worker_name,
    )
    print(
        "Max jobs       :",
        args.max_jobs,
    )
    print(
        "Telegram bot ID:",
        actual_bot_id,
    )
    print()

    processed = 0
    completed = 0
    failed = 0

    while processed < args.max_jobs:
        with Session(engine) as db:
            try:
                action = (
                    claim_next_production_membership_action(
                        db=db,
                        worker_name=args.worker_name,
                    )
                )

                if action is None:
                    db.rollback()
                    print(
                        "Queue production "
                        "membership kosong."
                    )
                    break

                action_id = action.id
                action_type = action.action_type
                user_id = action.user_id
                chat_id = action.chat_id

                db.commit()

            except Exception:
                db.rollback()
                raise

        print(
            f"Claimed #{action_id} "
            f"{action_type} "
            f"user={user_id} "
            f"chat={chat_id}"
        )

        api_called = False

        with Session(engine) as db:
            try:
                action = db.get(
                    TelegramAction,
                    action_id,
                )

                if action is None:
                    raise RuntimeError(
                        "Action hilang setelah claim."
                    )

                validate_production_membership_action(
                    action
                )

                api_called = True

                result = (
                    execute_production_membership_action(
                        action=action,
                        executor=executor,
                    )
                )

                complete_processing_action(
                    db=db,
                    action_id=action_id,
                    worker_name=args.worker_name,
                    result=result.to_dict(),
                )

                db.commit()

                completed += 1

                print(
                    "  Result: COMPLETED"
                )

            except Exception as exc:
                db.rollback()

                with Session(engine) as fail_db:
                    try:
                        fail_processing_action(
                            db=fail_db,
                            action_id=action_id,
                            worker_name=args.worker_name,
                            error_message=str(exc),
                            result={
                                "success": False,
                                "execution_mode": (
                                    "live_production"
                                ),
                                "telegram_api_called": (
                                    api_called
                                ),
                            },
                        )

                        fail_db.commit()

                    except Exception:
                        fail_db.rollback()
                        raise

                failed += 1

                print(
                    "  Result: FAILED"
                )
                print(
                    "  Error :",
                    str(exc),
                )

        processed += 1

        if (
            processed < args.max_jobs
            and args.delay
        ):
            time.sleep(
                args.delay
            )

    print()
    print(
        "Processed:",
        processed,
    )
    print(
        "Completed:",
        completed,
    )
    print(
        "Failed   :",
        failed,
    )


if __name__ == "__main__":
    main()
