import os
from datetime import datetime, timezone

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import (
    BroadcastJob,
    BroadcastJobRecipient,
)
from app.services.broadcast_worker_service import (
    claim_next_broadcast_job,
    claim_next_broadcast_recipient,
    process_broadcast_recipient,
    refresh_broadcast_job_counters,
)
from app.services.telegram_api_client import (
    get_payment_telegram_client,
)


def main() -> int:
    if settings.app_env != "staging":
        raise RuntimeError(
            "APP_ENV harus staging."
        )

    raw_user_id = os.environ.get(
        "TELEGRAM_BROADCAST_STAGING_USER_IDS",
        "",
    ).strip()

    if "," in raw_user_id:
        raise RuntimeError(
            "Smoke test hanya boleh memakai "
            "tepat 1 Telegram user_id."
        )

    user_id = int(raw_user_id)

    client = get_payment_telegram_client()

    me = client.get_me()

    expected_bot_id = (
        settings
        .telegram_payment_expected_bot_id
    )

    if expected_bot_id <= 0:
        raise RuntimeError(
            "TELEGRAM_PAYMENT_EXPECTED_BOT_ID "
            "belum diisi."
        )

    if me.get("id") != expected_bot_id:
        raise RuntimeError(
            "Bot identity mismatch."
        )

    engine = create_engine(
        "sqlite:///:memory:"
    )

    BroadcastJob.__table__.create(
        engine
    )

    BroadcastJobRecipient.__table__.create(
        engine
    )

    with Session(engine) as db:
        job = BroadcastJob(
            id=1,
            idempotency_key=(
                "staging-worker-smoke-001"
            ),
            template_id=1,
            audience="all_users",
            status="planned",
            template_name=(
                "Staging Worker Smoke"
            ),
            media_type="text",
            file_id=None,
            caption=(
                "<b>VIRALINMAS WORKER TEST</b>\n\n"
                "Pipeline broadcast worker staging "
                "berhasil."
            ),
            button_text=None,
            button_url=None,
            target_count=1,
            sent_count=0,
            failed_count=0,
            skipped_count=0,
            created_by=1,
            execution_requested_by=1,
            execution_requested_at=datetime.now(timezone.utc),
            reason="staging worker smoke",
        )

        recipient = BroadcastJobRecipient(
            id=1,
            job_id=1,
            user_id=user_id,
            status="planned",
        )

        db.add_all(
            [
                job,
                recipient,
            ]
        )

        db.commit()

        claimed_job = (
            claim_next_broadcast_job(
                db
            )
        )

        if claimed_job is None:
            raise RuntimeError(
                "Job gagal di-claim."
            )

        claimed_recipient = (
            claim_next_broadcast_recipient(
                db,
                job_id=claimed_job.id,
            )
        )

        if claimed_recipient is None:
            raise RuntimeError(
                "Recipient gagal di-claim."
            )

        db.commit()

        process_broadcast_recipient(
            db=db,
            client=client,
            job=claimed_job,
            recipient=claimed_recipient,
            max_attempts=1,
            retry_base_seconds=1,
        )

        refresh_broadcast_job_counters(
            db,
            job=claimed_job,
        )

        db.commit()

        print(
            "BOT:",
            f"@{me.get('username')}",
            "| ID:",
            me.get("id"),
        )

        print(
            "JOB STATUS:",
            claimed_job.status,
        )

        print(
            "RECIPIENT STATUS:",
            claimed_recipient.status,
        )

        print(
            "COUNTERS:",
            f"target={claimed_job.target_count}",
            f"sent={claimed_job.sent_count}",
            f"failed={claimed_job.failed_count}",
        )

        if (
            claimed_job.status != "completed"
            or claimed_recipient.status
            != "sent"
            or claimed_job.sent_count != 1
        ):
            raise RuntimeError(
                "Staging worker pipeline gagal."
            )

    print(
        "BROADCAST WORKER STAGING: PASS"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
