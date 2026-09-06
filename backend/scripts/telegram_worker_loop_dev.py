import argparse
import time

from sqlalchemy.orm import Session

from app.db.session import engine
from app.services.telegram_worker_service import (
    claim_next_planned_action,
    complete_processing_action,
    recover_stale_processing_actions,
)


ACTION_TYPE = (
    "dev_worker_simulation"
)


def verify_dev_database() -> None:
    if (
        engine.url.database
        != "viralinmas_dev"
    ):
        raise SystemExit(
            "STOP: worker DEV hanya boleh "
            "berjalan di viralinmas_dev."
        )


def parse_args():
    parser = argparse.ArgumentParser(
        description=(
            "VIRALINMAS Telegram "
            "Worker Loop DEV"
        )
    )

    parser.add_argument(
        "--worker-name",
        default="dev-worker-loop-1",
    )

    parser.add_argument(
        "--max-jobs",
        type=int,
        default=20,
    )

    parser.add_argument(
        "--stale-seconds",
        type=int,
        default=120,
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

    processed = 0

    print("=" * 70)
    print(
        "VIRALINMAS TELEGRAM "
        "WORKER LOOP DEV"
    )
    print("=" * 70)

    print(
        "Worker:",
        args.worker_name,
    )

    print(
        "Max jobs:",
        args.max_jobs,
    )

    print(
        "Action type:",
        ACTION_TYPE,
    )

    print(
        "Telegram API: DISABLED"
    )

    print()

    while (
        processed
        < args.max_jobs
    ):
        with Session(engine) as db:
            try:
                recovered = (
                    recover_stale_processing_actions(
                        db=db,

                        worker_name=(
                            args.worker_name
                        ),

                        stale_after_seconds=(
                            args.stale_seconds
                        ),

                        bot_key="payment",

                        action_type=(
                            ACTION_TYPE
                        ),
                    )
                )

                db.commit()

            except Exception:
                db.rollback()
                raise

        if recovered:
            print(
                "Recovered stale:",
                len(recovered),
            )

        with Session(engine) as db:
            try:
                action = (
                    claim_next_planned_action(
                        db=db,

                        worker_name=(
                            args.worker_name
                        ),

                        bot_key="payment",

                        action_type=(
                            ACTION_TYPE
                        ),
                    )
                )

                if action is None:
                    db.rollback()

                    print(
                        "Queue kosong."
                    )

                    break

                action_id = (
                    action.id
                )

                attempt = (
                    action.attempt_count
                )

                db.commit()

            except Exception:
                db.rollback()
                raise

        print(
            f"Claimed #{action_id}",
            f"attempt={attempt}",
        )

        # Tidak ada Telegram API.
        # Ini hanya simulasi kerja worker.

        with Session(engine) as db:
            try:
                action = (
                    complete_processing_action(
                        db=db,

                        action_id=(
                            action_id
                        ),

                        worker_name=(
                            args.worker_name
                        ),

                        result={
                            "success": True,

                            "simulated": True,

                            "worker_loop_dev": True,

                            "telegram_api_called": False,

                            "message": (
                                "Processed by "
                                "DEV worker loop."
                            ),
                        },
                    )
                )

                db.commit()

            except Exception:
                db.rollback()
                raise

        processed += 1

        print(
            f"Completed #{action_id}"
        )

        if (
            args.delay > 0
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
        "Telegram API Called: False"
    )


if __name__ == "__main__":
    main()