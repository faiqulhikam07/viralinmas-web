import argparse
from pathlib import Path
import sys
import time

from sqlalchemy.orm import Session


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.config import settings
from app.db.session import engine
from app.services.payment_support_worker_service import (
    claim_next_support_action,
    execute_support_action,
    recover_stale_support_actions,
    verify_production_support_worker_runtime,
)
from app.services.telegram_api_client import get_payment_telegram_client


def parse_args():
    parser = argparse.ArgumentParser(
        description="VIRALINMAS production payment support worker."
    )
    parser.add_argument("--worker-name", default="support-production-1")
    parser.add_argument("--max-jobs", type=int, default=20)
    parser.add_argument("--delay", type=float, default=0.5)
    parser.add_argument("--stale-seconds", type=int, default=120)
    parser.add_argument(
        "--execute-production",
        action="store_true",
        help="Explicit unlock untuk menjalankan production support actions.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if not args.execute_production:
        raise SystemExit("STOP: --execute-production wajib diberikan.")
    if args.max_jobs <= 0 or args.stale_seconds <= 0:
        raise SystemExit("STOP: --max-jobs dan --stale-seconds harus > 0.")
    if args.delay < 0:
        raise SystemExit("STOP: --delay tidak valid.")

    verify_production_support_worker_runtime()
    client = get_payment_telegram_client()
    actual_bot_id = int(client.get_me()["id"])
    if actual_bot_id != settings.telegram_payment_expected_bot_id:
        raise SystemExit(
            "STOP: token Telegram bukan payment bot production yang di-allowlist."
        )

    print("=" * 72)
    print("VIRALINMAS PRODUCTION SUPPORT WORKER")
    print("=" * 72)
    print("Database       :", engine.url.database)
    print("Environment    :", settings.app_env)
    print("Worker         :", args.worker_name)
    print("Max jobs       :", args.max_jobs)
    print("Telegram bot ID:", actual_bot_id)

    processed = completed = failed = 0
    while processed < args.max_jobs:
        with Session(engine) as recovery_db:
            recovered = recover_stale_support_actions(
                recovery_db,
                worker_name=args.worker_name,
                stale_after_seconds=args.stale_seconds,
            )
            recovery_db.commit()
        if recovered:
            print("Recovered stale:", len(recovered))

        with Session(engine) as claim_db:
            action = claim_next_support_action(
                claim_db,
                worker_name=args.worker_name,
            )
            if action is None:
                claim_db.rollback()
                print("Queue production support kosong.")
                break
            action_id = int(action.id)
            action_type = action.action_type
            ticket_id = (action.payload or {}).get("support_ticket_id")
            claim_db.commit()

        print(f"Claimed #{action_id} {action_type} ticket={ticket_id}")
        try:
            with Session(engine) as execute_db:
                result = execute_support_action(
                    execute_db,
                    action_id=action_id,
                    worker_name=args.worker_name,
                    client=client,
                )
            completed += 1
            print("  Result: COMPLETED", result["ticket_status"])
        except Exception as exc:
            failed += 1
            print("  Result: FAILED")
            print("  Error :", str(exc))

        processed += 1
        if processed < args.max_jobs and args.delay:
            time.sleep(args.delay)

    print("Processed:", processed)
    print("Completed:", completed)
    print("Failed   :", failed)


if __name__ == "__main__":
    main()
