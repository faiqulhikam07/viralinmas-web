"""Bounded staging transaction worker; dry-run is the safe default."""

import argparse
from pathlib import Path
import sys

from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.config import settings
from app.db.session import engine
from app.models import TelegramAction
from app.services.payment_transaction_worker_service import (
    claim_next_staging_transaction_action,
    execute_transaction_decision_action,
    verify_staging_transaction_worker_runtime,
)
from app.services.telegram_api_client import get_payment_telegram_client


def parse_args():
    parser = argparse.ArgumentParser(description="VIRALINMAS staging transaction worker.")
    parser.add_argument("--worker-name", default="transaction-staging-1")
    parser.add_argument("--max-jobs", type=int, default=1)
    parser.add_argument(
        "--execute-staging",
        action="store_true",
        help="Explicit opt-in; without it this command performs no DB claim or Telegram request.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.max_jobs <= 0:
        raise SystemExit("STOP: --max-jobs harus > 0.")
    if not args.execute_staging:
        print("DRY-RUN: staging transaction worker tidak melakukan claim atau Telegram request.")
        print("Environment:", settings.app_env)
        print("Database:", engine.url.database or "<none>")
        return

    verify_staging_transaction_worker_runtime()
    client = get_payment_telegram_client()
    actual_bot_id = int(client.get_me()["id"])
    if actual_bot_id != settings.telegram_transaction_staging_expected_bot_id:
        raise SystemExit("STOP: token Telegram bukan staging payment bot yang di-allowlist.")

    processed = 0
    while processed < args.max_jobs:
        with Session(engine) as db:
            action = claim_next_staging_transaction_action(
                db, worker_name=args.worker_name
            )
            if action is None:
                db.rollback()
                print("Queue staging transaction kosong.")
                break
            action_id = int(action.id)
            db.commit()
        with Session(engine) as db:
            execute_transaction_decision_action(
                db,
                action_id=action_id,
                worker_name=args.worker_name,
                client=client,
                expected_environment="staging",
            )
        processed += 1
    print("Processed:", processed)


if __name__ == "__main__":
    main()
