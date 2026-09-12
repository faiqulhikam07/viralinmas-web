import argparse
import time

from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import engine
from app.services.telegram_api_client import (
    get_payment_telegram_client,
)
from app.services.telegram_executor import (
    LiveTelegramExecutor,
)
from app.services.telegram_membership_production_service import (
    claim_next_production_membership_action,
    execute_claimed_production_membership_action,
    recover_stale_production_membership_actions,
    verify_production_worker_runtime,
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
    cancelled = 0
    failed = 0

    with Session(engine) as recovery_db:
        recovered = recover_stale_production_membership_actions(
            recovery_db,
            worker_name=args.worker_name,
        )
        recovery_db.commit()
    if recovered:
        print("Recovered stale actions:", len(recovered))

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

        with Session(engine) as db:
            try:
                result = execute_claimed_production_membership_action(
                    db,
                    action_id=action_id,
                    worker_name=args.worker_name,
                    executor=executor,
                )

                if result["action_status"] == "cancelled":
                    cancelled += 1
                    print("  Result: CANCELLED")
                    print("  Reason:", result["reason"])
                else:
                    completed += 1
                    print("  Result: COMPLETED")

            except Exception as exc:
                db.rollback()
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
    print(
        "Cancelled:",
        cancelled,
    )


if __name__ == "__main__":
    main()
