import argparse

from sqlalchemy.orm import Session

from app.db.session import engine
from app.services.telegram_worker_service import (
    recover_stale_processing_actions,
)


def verify_dev_database() -> None:
    if (
        engine.url.database
        != "viralinmas_dev"
    ):
        raise SystemExit(
            "STOP: hanya boleh "
            "di viralinmas_dev."
        )


def parse_args():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--stale-seconds",
        type=int,
        default=120,
    )

    parser.add_argument(
        "--worker-name",
        default=(
            "dev-stale-recovery"
        ),
    )

    return parser.parse_args()


def main() -> None:
    verify_dev_database()

    args = parse_args()

    with Session(engine) as db:
        try:
            actions = (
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
                        "dev_worker_simulation"
                    ),
                )
            )

            db.commit()

        except Exception:
            db.rollback()
            raise

        print("=" * 60)
        print(
            "STALE PROCESSING RECOVERY"
        )
        print("=" * 60)

        print(
            "Recovered:",
            len(actions),
        )

        for action in actions:
            print(
                f"#{action.id}",
                "→",
                action.status,
                "| attempts:",
                action.attempt_count,
            )

        print(
            "Telegram API Called: False"
        )


if __name__ == "__main__":
    main()