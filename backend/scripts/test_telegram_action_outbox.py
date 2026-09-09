from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import engine
from app.models import (
    TelegramAction,
    VipPackage,
)
from app.services.telegram_action_service import (
    enqueue_membership_action,
)


DEV_USER_ID = 990000001

IDEMPOTENCY_KEY = (
    "DEV-OUTBOX-MEMBERSHIP-REVOKE-0001"
)


def verify_dev_database() -> None:
    if (
        engine.url.database
        != "viralinmas_dev"
    ):
        raise SystemExit(
            "STOP: script hanya boleh "
            "berjalan di viralinmas_dev."
        )


def main() -> None:
    verify_dev_database()

    with Session(engine) as db:
        package = db.scalar(
            select(VipPackage)
            .where(
                VipPackage.nama.ilike(
                    "DEV Test Package%"
                )
            )
            .order_by(
                VipPackage.id.desc()
            )
        )

        if package is None:
            raise SystemExit(
                "STOP: DEV Test Package "
                "tidak ditemukan."
            )

        existing_before = db.scalar(
            select(TelegramAction)
            .where(
                TelegramAction.idempotency_key
                == IDEMPOTENCY_KEY
            )
        )

        print("=" * 70)
        print(
            "VIRALINMAS TELEGRAM "
            "ACTION OUTBOX TEST"
        )
        print("=" * 70)

        print(
            f"Database      : "
            f"{engine.url.database}"
        )

        print(
            f"User ID       : "
            f"{DEV_USER_ID}"
        )

        print(
            f"Package ID    : "
            f"{package.id}"
        )

        print(
            f"Package       : "
            f"{package.nama}"
        )

        print(
            f"Group ID      : "
            f"{package.group_id}"
        )

        print(
            f"Existing job  : "
            f"{'YES' if existing_before else 'NO'}"
        )

        print()

        try:
            action = (
                enqueue_membership_action(
                    db=db,
                    membership_action=(
                        "revoke"
                    ),
                    bot_key="payment",
                    user_id=DEV_USER_ID,
                    package_id=package.id,
                    chat_id=package.group_id,
                    idempotency_key=(
                        IDEMPOTENCY_KEY
                    ),
                    created_by=1,
                    payload={
                        "environment": (
                            "development"
                        ),
                        "source": (
                            "outbox_test_script"
                        ),
                        "dry_run": True,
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

        print(
            f"Action ID      : "
            f"{action.id}"
        )

        print(
            f"Action Type    : "
            f"{action.action_type}"
        )

        print(
            f"Bot Key        : "
            f"{action.bot_key}"
        )

        print(
            f"Membership     : "
            f"{action.membership_action}"
        )

        print(
            f"Status         : "
            f"{action.status}"
        )

        print(
            f"Attempts       : "
            f"{action.attempt_count}"
        )

        print(
            f"Idempotency    : "
            f"{action.idempotency_key}"
        )

        print(
            f"Processed At   : "
            f"{action.processed_at}"
        )

        print()

        count_same_key = db.scalar(
            select(
                TelegramAction
            )
            .where(
                TelegramAction.idempotency_key
                == IDEMPOTENCY_KEY
            )
        )

        if count_same_key is None:
            raise RuntimeError(
                "Outbox record gagal ditemukan "
                "setelah commit."
            )

        print(
            "OUTBOX TEST : OK"
        )

        print(
            "Telegram API: NOT CALLED"
        )


if __name__ == "__main__":
    main()