import sys
import time

from sqlalchemy import text

from app.core.config import settings
from app.db.session import (
    SessionLocal,
    engine,
)
from app.models import (
    BroadcastJob,
    BroadcastJobRecipient,
)
from app.services.broadcast_worker_service import (
    claim_next_broadcast_job,
    claim_next_broadcast_recipient,
    process_broadcast_recipient,
    recover_stuck_broadcast_recipients,
    refresh_broadcast_job_counters,
)
from app.services.telegram_api_client import (
    get_payment_telegram_client,
)


ADVISORY_LOCK_KEY = 2026090701


class BroadcastWorkerSafetyError(
    Exception
):
    pass


def verify_runtime() -> None:
    if not engine.url.drivername.startswith(
        "postgresql"
    ):
        raise BroadcastWorkerSafetyError(
            "Broadcast worker wajib PostgreSQL."
        )

    if settings.app_env != "production":
        raise BroadcastWorkerSafetyError(
            "APP_ENV harus production."
        )

    expected_db = (
        settings
        .payment_import_production_database
        .strip()
    )

    if not expected_db:
        raise BroadcastWorkerSafetyError(
            "Production database belum "
            "dikonfigurasi."
        )

    if engine.url.database != expected_db:
        raise BroadcastWorkerSafetyError(
            "Database worker bukan exact "
            "production database."
        )

    if (
        settings.telegram_live_execution
        is not True
    ):
        raise BroadcastWorkerSafetyError(
            "TELEGRAM_LIVE_EXECUTION "
            "harus true."
        )

    if (
        settings
        .telegram_broadcast_execution_enabled
        is not True
    ):
        raise BroadcastWorkerSafetyError(
            "TELEGRAM_BROADCAST_EXECUTION_ENABLED "
            "harus true."
        )

    if (
        settings.telegram_payment_bot_token
        is None
    ):
        raise BroadcastWorkerSafetyError(
            "Telegram payment token "
            "belum tersedia."
        )

    if (
        settings.telegram_payment_expected_bot_id
        <= 0
    ):
        raise BroadcastWorkerSafetyError(
            "Expected Telegram bot id "
            "belum valid."
        )


def verify_bot_identity():
    client = (
        get_payment_telegram_client()
    )

    me = client.get_me()

    actual_bot_id = me.get(
        "id"
    )

    if (
        actual_bot_id
        != settings
        .telegram_payment_expected_bot_id
    ):
        raise BroadcastWorkerSafetyError(
            "Telegram bot identity mismatch."
        )

    return client


def main() -> int:
    verify_runtime()

    client = verify_bot_identity()

    with engine.connect() as lock_conn:
        acquired = lock_conn.execute(
            text(
                "SELECT pg_try_advisory_lock"
                "(:lock_key)"
            ),
            {
                "lock_key":
                    ADVISORY_LOCK_KEY,
            },
        ).scalar_one()

        if acquired is not True:
            raise BroadcastWorkerSafetyError(
                "Broadcast worker lain "
                "sudah aktif."
            )

        try:
            with SessionLocal() as db:
                recovered = (
                    recover_stuck_broadcast_recipients(
                        db
                    )
                )

                db.commit()

                print(
                    "[BROADCAST] recovered:",
                    recovered,
                )

            while True:
                with SessionLocal() as db:
                    job = (
                        claim_next_broadcast_job(
                            db
                        )
                    )

                    if job is None:
                        db.rollback()
                        break

                    job_id = job.id

                    db.commit()

                while True:
                    with SessionLocal() as db:
                        job = db.get(
                            BroadcastJob,
                            job_id,
                        )

                        if (
                            job is None
                            or job.status
                            == "cancelled"
                        ):
                            break

                        recipient = (
                            claim_next_broadcast_recipient(
                                db,
                                job_id=job_id,
                            )
                        )

                        if recipient is None:
                            refresh_broadcast_job_counters(
                                db,
                                job=job,
                            )

                            db.commit()
                            break

                        recipient_id = (
                            recipient.id
                        )

                        db.commit()

                    with SessionLocal() as db:
                        job = db.get(
                            BroadcastJob,
                            job_id,
                        )

                        recipient = db.get(
                            BroadcastJobRecipient,
                            recipient_id,
                        )

                        if (
                            job is None
                            or recipient is None
                        ):
                            raise RuntimeError(
                                "Broadcast worker state "
                                "tidak ditemukan."
                            )

                        process_broadcast_recipient(
                            db=db,
                            client=client,
                            job=job,
                            recipient=recipient,
                            max_attempts=(
                                settings
                                .telegram_broadcast_max_attempts
                            ),
                            retry_base_seconds=(
                                settings
                                .telegram_broadcast_retry_base_seconds
                            ),
                        )

                        refresh_broadcast_job_counters(
                            db,
                            job=job,
                        )

                        db.commit()

                    time.sleep(
                        settings
                        .telegram_broadcast_rate_limit_seconds
                    )

            print(
                "[BROADCAST] queue kosong."
            )

            return 0

        finally:
            lock_conn.execute(
                text(
                    "SELECT pg_advisory_unlock"
                    "(:lock_key)"
                ),
                {
                    "lock_key":
                        ADVISORY_LOCK_KEY,
                },
            )


if __name__ == "__main__":
    try:
        raise SystemExit(
            main()
        )

    except Exception as exc:
        print(
            "[BROADCAST] STOP:",
            str(exc),
            file=sys.stderr,
        )

        raise
