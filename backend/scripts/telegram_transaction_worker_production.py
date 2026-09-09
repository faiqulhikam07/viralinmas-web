import argparse
from pathlib import Path
import sys
import time

from sqlalchemy import select
from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.config import settings
from app.db.session import engine
from app.models import TelegramAction
from app.services.payment_transaction_worker_service import (
    PaymentTransactionAmbiguousDeliveryError,
    claim_next_production_transaction_action,
    execute_transaction_decision_action,
    verify_production_transaction_worker_runtime,
)
from app.services.telegram_api_client import get_payment_telegram_client
from app.services.telegram_worker_service import fail_processing_action


def parse_args():
    parser = argparse.ArgumentParser(
        description="VIRALINMAS production payment transaction decision worker."
    )
    parser.add_argument("--worker-name", default="transaction-production-1")
    parser.add_argument("--max-jobs", type=int, default=20)
    parser.add_argument("--delay", type=float, default=0.5)
    parser.add_argument(
        "--execute-production",
        action="store_true",
        help="Explicit unlock untuk menjalankan production transaction actions.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if not args.execute_production:
        raise SystemExit("STOP: --execute-production wajib diberikan.")
    if args.max_jobs <= 0:
        raise SystemExit("STOP: --max-jobs harus > 0.")
    if args.delay < 0:
        raise SystemExit("STOP: --delay tidak valid.")

    verify_production_transaction_worker_runtime()
    client = get_payment_telegram_client()
    me = client.get_me()
    actual_bot_id = int(me["id"])
    if actual_bot_id != settings.telegram_payment_expected_bot_id:
        raise SystemExit("STOP: token Telegram bukan payment bot production yang di-allowlist.")

    print("=" * 72)
    print("VIRALINMAS PRODUCTION TRANSACTION WORKER")
    print("=" * 72)
    print("Database       :", engine.url.database)
    print("Environment    :", settings.app_env)
    print("Worker         :", args.worker_name)
    print("Max jobs       :", args.max_jobs)
    print("Telegram bot ID:", actual_bot_id)
    print()

    processed = completed = failed = 0
    while processed < args.max_jobs:
        with Session(engine) as db:
            try:
                action = claim_next_production_transaction_action(
                    db, worker_name=args.worker_name
                )
                if action is None:
                    db.rollback()
                    print("Queue production transaction kosong.")
                    break
                action_id = int(action.id)
                action_type = action.action_type
                transaction_id = (action.payload or {}).get("transaction_id")
                db.commit()
            except Exception:
                db.rollback()
                raise

        print(f"Claimed #{action_id} {action_type} transaction={transaction_id}")

        try:
            with Session(engine) as db:
                result = execute_transaction_decision_action(
                    db,
                    action_id=action_id,
                    worker_name=args.worker_name,
                    client=client,
                )
            completed += 1
            print("  Result: COMPLETED", result.get("transaction_status"))
        except Exception as exc:
            ambiguous = isinstance(exc, PaymentTransactionAmbiguousDeliveryError)
            with Session(engine) as fail_db:
                action = fail_db.scalar(
                    select(TelegramAction)
                    .where(TelegramAction.id == action_id)
                    .with_for_update()
                )
                if action is not None and action.status == "processing":
                    try:
                        fail_processing_action(
                            db=fail_db,
                            action_id=action_id,
                            worker_name=args.worker_name,
                            error_message=str(exc),
                            result={
                                "success": False,
                                "execution_mode": "live_production",
                                "ambiguous_delivery": ambiguous,
                                "manual_recovery_required": ambiguous,
                            },
                        )
                        fail_db.commit()
                    except Exception:
                        fail_db.rollback()
                        raise
            failed += 1
            print("  Result: FAILED")
            print("  Error :", str(exc))
            if ambiguous:
                print("  SAFETY: ambiguous delivery; manual verification required.")

        processed += 1
        if processed < args.max_jobs and args.delay:
            time.sleep(args.delay)

    print()
    print("Processed:", processed)
    print("Completed:", completed)
    print("Failed   :", failed)


if __name__ == "__main__":
    main()
