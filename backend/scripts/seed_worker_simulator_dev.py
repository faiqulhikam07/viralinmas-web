from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import engine
from app.models import VipPackage
from app.services.telegram_action_service import (
    enqueue_telegram_action,
)


DEV_USER_ID = 990000001


def verify_dev_database() -> None:
    if (
        engine.url.database
        != "viralinmas_dev"
    ):
        raise SystemExit(
            "STOP: hanya boleh berjalan "
            "di viralinmas_dev."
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

        simulation_id = str(
            uuid4()
        )

        try:
            action = enqueue_telegram_action(
                db=db,

                action_type=(
                    "dev_worker_simulation"
                ),

                bot_key="payment",

                user_id=DEV_USER_ID,

                package_id=package.id,

                chat_id=package.group_id,

                membership_action=None,

                idempotency_key=(
                    "dev-worker-simulation:"
                    f"{simulation_id}"
                ),

                created_by=1,

                payload={
                    "environment": (
                        "development"
                    ),
                    "source": (
                        "worker_simulator_dev"
                    ),
                    "simulation_allowed": True,
                    "execution_enabled": False,
                    "telegram_api_called": False,
                    "simulation_id": (
                        simulation_id
                    ),
                },
            )

            db.commit()

            db.refresh(
                action
            )

        except Exception:
            db.rollback()
            raise

        print("=" * 60)
        print(
            "DEV WORKER SIMULATOR JOB CREATED"
        )
        print("=" * 60)

        print(
            "Action ID :",
            action.id,
        )

        print(
            "Status    :",
            action.status,
        )

        print(
            "User ID   :",
            action.user_id,
        )

        print(
            "Package   :",
            action.package_id,
        )

        print(
            "SIMULATION ALLOWED :",
            action.payload.get(
                "simulation_allowed"
            ),
        )

        print(
            "TELEGRAM API CALLED :",
            False,
        )


if __name__ == "__main__":
    main()