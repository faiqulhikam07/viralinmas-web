import argparse
import time

from sqlalchemy.orm import Session

from app.db.session import engine
from app.models import TelegramAction

from app.services.telegram_executor import (
    DryRunTelegramExecutor,
)

from app.services.telegram_membership_worker_service import (
    claim_next_dry_run_membership_action,
    execute_membership_telegram_action,
)

from app.services.telegram_worker_service import (
    complete_processing_action,
    fail_processing_action,
)


def verify_dev_database() -> None:
    if (
        engine.url.database
        != "viralinmas_dev"
    ):
        raise SystemExit(
            "STOP: membership worker DEV "
            "hanya boleh berjalan "
            "di viralinmas_dev."
        )


def parse_args():
    parser = argparse.ArgumentParser(
        description=(
            "VIRALINMAS Telegram "
            "Membership Worker DEV"
        )
    )

    parser.add_argument(
        "--worker-name",
        default=(
            "membership-dry-run-1"
        ),
    )

    parser.add_argument(
        "--max-jobs",
        type=int,
        default=20,
    )

    parser.add_argument(
        "--delay",
        type=float,
        default=0.2,
    )

    return parser.parse_args()


def main() -> None:
    verify_dev_database()

    args = parse_args()

    executor = (
        DryRunTelegramExecutor()
    )

    processed = 0
    completed = 0
    failed = 0

    print("=" * 70)

    print(
        "VIRALINMAS TELEGRAM "
        "MEMBERSHIP WORKER DEV"
    )

    print("=" * 70)

    print(
        "Worker         :",
        args.worker_name,
    )

    print(
        "Execution Mode : DRY RUN"
    )

    print(
        "Telegram API   : DISABLED"
    )

    print(
        "Max Jobs       :",
        args.max_jobs,
    )

    print()

    while (
        processed
        < args.max_jobs
    ):
        with Session(engine) as db:
            try:
                action = (
                    claim_next_dry_run_membership_action(
                        db=db,

                        worker_name=(
                            args.worker_name
                        ),
                    )
                )

                if action is None:
                    db.rollback()

                    print(
                        "Queue membership "
                        "dry-run kosong."
                    )

                    break

                action_id = (
                    action.id
                )

                action_type = (
                    action.action_type
                )

                user_id = (
                    action.user_id
                )

                chat_id = (
                    action.chat_id
                )

                attempt = (
                    action.attempt_count
                )

                db.commit()

            except Exception:
                db.rollback()
                raise

        print(
            f"Claimed #{action_id}"
        )

        print(
            "  Action  :",
            action_type,
        )

        print(
            "  User    :",
            user_id,
        )

        print(
            "  Chat    :",
            chat_id,
        )

        print(
            "  Attempt :",
            attempt,
        )

        with Session(engine) as db:
            try:
                action = db.get(
                    TelegramAction,
                    action_id,
                )

                if action is None:
                    raise RuntimeError(
                        "Action tidak ditemukan "
                        "setelah claim."
                    )

                try:
                    result = (
                        execute_membership_telegram_action(
                            action=action,
                            executor=executor,
                        )
                    )

                except Exception as exc:
                    action = (
                        fail_processing_action(
                            db=db,

                            action_id=(
                                action_id
                            ),

                            worker_name=(
                                args.worker_name
                            ),

                            error_message=str(
                                exc
                            ),

                            result={
                                "success": False,

                                "execution_mode": (
                                    "dry_run"
                                ),

                                "telegram_api_called": (
                                    False
                                ),
                            },
                        )
                    )

                    db.commit()

                    failed += 1

                    print(
                        "  Result  : FAILED"
                    )

                    print(
                        "  Error   :",
                        str(exc),
                    )

                else:
                    action = (
                        complete_processing_action(
                            db=db,

                            action_id=(
                                action_id
                            ),

                            worker_name=(
                                args.worker_name
                            ),

                            result=(
                                result.to_dict()
                            ),
                        )
                    )

                    db.commit()

                    completed += 1

                    print(
                        "  Result  : COMPLETED"
                    )

                    print(
                        "  Mode    :",
                        result.execution_mode,
                    )

                    print(
                        "  API     :",
                        result.telegram_api_called,
                    )

            except Exception:
                db.rollback()
                raise

        processed += 1

        print()

        if (
            args.delay > 0
        ):
            time.sleep(
                args.delay
            )

    print("=" * 70)

    print(
        "Processed       :",
        processed,
    )

    print(
        "Completed       :",
        completed,
    )

    print(
        "Failed          :",
        failed,
    )

    print(
        "Telegram API    : NOT CALLED"
    )


if __name__ == "__main__":
    main()