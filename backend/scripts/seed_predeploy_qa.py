"""Seed isolated non-production identities for VIR-WEB-009 browser QA."""
from __future__ import annotations

import json
import os
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import delete, select

from app.auth.session import hash_session_token
from app.core.config import settings
from app.db.session import SessionLocal, engine
from app.models import Customer, CustomerSession
from app.services.product_catalog_service import seed_payment_bot_catalog


QA_DATABASE = "viralinmas_qa_test"
QA_CUSTOMERS = (
    (9900000901, "qa_customer"),
    (9900000902, "qa_other"),
)


def _customer(db, telegram_user_id: int, username: str) -> Customer:
    customer = db.scalar(
        select(Customer).where(Customer.telegram_user_id == telegram_user_id)
    )
    if customer is None:
        customer = Customer(
            telegram_user_id=telegram_user_id,
            telegram_username=username,
            is_active=True,
        )
        db.add(customer)
        db.flush()
    else:
        customer.telegram_username = username
        customer.is_active = True
        db.flush()
    return customer


def seed() -> None:
    if settings.app_env != "test":
        raise RuntimeError("Pre-deploy QA seed hanya boleh berjalan pada APP_ENV=test.")
    if engine.url.database != QA_DATABASE:
        raise RuntimeError(
            f"Pre-deploy QA seed wajib database {QA_DATABASE!r}; "
            f"database aktual={engine.url.database!r}."
        )

    output = Path(
        os.environ.get("QA_RUNTIME_FILE", "/tmp/viralinmas-predeploy-qa.json")
    )
    output.parent.mkdir(parents=True, exist_ok=True)

    with SessionLocal() as db:
        seed_payment_bot_catalog(db)

        customers = [
            _customer(db, telegram_user_id, username)
            for telegram_user_id, username in QA_CUSTOMERS
        ]
        customer_ids = [customer.id for customer in customers]

        db.execute(
            delete(CustomerSession).where(
                CustomerSession.customer_id.in_(customer_ids)
            )
        )

        expires_at = datetime.now(timezone.utc) + timedelta(hours=2)
        tokens: list[str] = []
        for customer in customers:
            token = secrets.token_urlsafe(48)
            tokens.append(token)
            db.add(
                CustomerSession(
                    customer_id=customer.id,
                    token_hash=hash_session_token(token),
                    expires_at=expires_at,
                )
            )
        db.commit()

    payload = {
        "customer_session": tokens[0],
        "other_customer_session": tokens[1],
    }
    output.write_text(json.dumps(payload), encoding="utf-8")
    try:
        output.chmod(0o600)
    except OSError:
        pass

    print("Pre-deploy QA fixtures ready (session credentials withheld).")


if __name__ == "__main__":
    seed()
