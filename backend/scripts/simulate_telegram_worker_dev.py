import argparse
import time

from sqlalchemy.orm import Session

from app.db.session import engine
from app.services.telegram_worker_service import (
    claim_next_planned_action,
    complete_processing_action,
    fail_processing_action,
)


SIMULATION_ACTION_TYPE = (
    "dev_worker_simulation"
)


def verify_dev_database() -> None:
    if (
        engine.url.database
        != "viralinmas_dev"
    ):
        raise SystemExit(
            "STOP: simulator hanya boleh "
            "berjalan di viralinmas_dev."
        )


def parse_args():
    parser = argparse.ArgumentParser(
        description=(
            "VIRALINMAS DEV Telegram "
            "Worker Queue Simulator"
        )
    )

    parser.add_argument(
        "--worker-name",
        default="dev-worker-1",
    )

    parser.add_argument(
        "--fail",
        action="store_true",
    )

    parser.add_argument(
        "--hold-lock-seconds",
        type=int,
        default=0,
    )

    return parser.parse_args()


def main() -> None:
    verify_dev_database()

    args = parse_args()

    with Session(engine) as db:
        print("=" * 70)
        print(
            "VIRALINMAS DEV WORKER CLAIM"
        )
        print("=" * 70)

        action = (
            claim_next_planned_action(
                db=db,
                worker_name=(
                    args.worker_name
                ),
                bot_key="payment",
                action_type=(
                    SIMULATION_ACTION_TYPE
                ),
            )
        )

        if action is None:
            db.rollback()

            print(
                "Tidak ada DEV simulation "
                "action berstatus planned."
            )

            print(
                "Telegram API Called: False"
            )

            return

        action_id = (
            action.id
        )

        print(
            "Claimed Action :",
            action.id,
        )

        print(
            "Status         :",
            action.status,
        )

        print(
            "Attempt        :",
            action.attempt_count,
        )

        print(
            "Worker         :",
            args.worker_name,
        )

        if (
            args.hold_lock_seconds
            > 0
        ):
            print(
                "Holding lock  :",
                args.hold_lock_seconds,
                "seconds",
            )

            time.sleep(
                args.hold_lock_seconds
            )

        # Commit claim:
        # processing menjadi terlihat
        # oleh worker lain.
        db.commit()

        print(
            "Claim Commit   : OK"
        )

        try:
            if args.fail:
                action = (
                    fail_processing_action(
                        db=db,
                        action_id=(
                            action_id
                        ),
                        worker_name=(
                            args.worker_name
                        ),
                        error_message=(
                            "DEV simulated "
                            "worker failure"
                        ),
                        result={
                            "simulated": True,
                            "success": False,
                            "telegram_api_called": False,
                        },
                    )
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
                        result={
                            "simulated": True,
                            "success": True,
                            "telegram_api_called": False,
                            "message": (
                                "DEV queue worker "
                                "simulation completed."
                            ),
                        },
                    )
                )

            db.commit()
            db.refresh(
                action
            )

        except Exception:
            db.rollback()
            raise

        print()
        print(
            "Final Status   :",
            action.status,
        )

        print(
            "Attempts       :",
            action.attempt_count,
        )

        print(
            "Last Error     :",
            action.last_error,
        )

        print(
            "Telegram API Called:",
            False,
        )


if __name__ == "__main__":
    main()