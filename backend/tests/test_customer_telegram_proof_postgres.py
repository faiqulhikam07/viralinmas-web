"""PostgreSQL behavior coverage for the trusted Telegram proof contract.

Run only against a fresh disposable PostgreSQL database:
CUSTOMER_TELEGRAM_PROOF_PG_TEST=1 APP_ENV=test DATABASE_URL=... \
CUSTOMER_TELEGRAM_PROOF_PG_TEST_PORT=55450 \
python -m pytest tests/test_customer_telegram_proof_postgres.py -q
"""

import hashlib
import os
import threading

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

if os.getenv("CUSTOMER_TELEGRAM_PROOF_PG_TEST") != "1":
    pytest.skip(
        "Trusted proof PostgreSQL tests require CUSTOMER_TELEGRAM_PROOF_PG_TEST=1",
        allow_module_level=True,
    )

if os.getenv("APP_ENV") != "test":
    raise RuntimeError("APP_ENV harus persis 'test'.")

from app.core.config import settings  # noqa: E402
from app.models import (  # noqa: E402
    CustomerTelegramLoginRequest,
    CustomerTelegramLoginRequestStatus,
    CustomerTelegramProofEvent,
)
from app.services.customer_telegram_login_service import (  # noqa: E402
    CustomerTelegramLoginRequestConflictError,
    create_customer_telegram_login_request,
)
from app.services.customer_telegram_proof_service import (  # noqa: E402
    CustomerTelegramProofError,
    accept_customer_telegram_proof,
)


_url = os.environ["DATABASE_URL"]
if not _url.startswith("postgresql+psycopg"):
    raise RuntimeError("Proof PostgreSQL test wajib memakai postgresql+psycopg.")
_engine = create_engine(_url, pool_size=5, max_overflow=5)


def _configure() -> None:
    settings.customer_telegram_auth_bot_key = "platform-login"
    settings.customer_telegram_proof_key_id = "platform-login-v1"
    settings.customer_telegram_proof_secret = "disposable-proof-secret"


def _new_request() -> str:
    with Session(_engine) as db:
        _, challenge, _ = create_customer_telegram_login_request(db)
        return challenge


def _accept(
    db: Session,
    challenge: str,
    user_id: int,
    event_id: str,
    payload_hash: str,
):
    return accept_customer_telegram_proof(
        db,
        challenge=challenge,
        telegram_user_id=user_id,
        telegram_username=f"user-{user_id}",
        bot_key="platform-login",
        key_id="platform-login-v1",
        event_id=event_id,
        payload_hash=payload_hash,
    )


def _event_hash(event_id: str) -> str:
    return hashlib.sha256(event_id.encode()).hexdigest()


def test_proof_replay_identity_and_rollback_contract():
    _configure()
    challenge = _new_request()
    payload_hash = "a" * 64
    with Session(_engine) as db:
        request = _accept(db, challenge, 10001, "event-1", payload_hash)
        db.commit()
        assert request.status == CustomerTelegramLoginRequestStatus.VERIFIED

    with Session(_engine) as db:
        replay = _accept(db, challenge, 10001, "event-1", payload_hash)
        db.commit()
        assert replay.verified_telegram_user_id == 10001

    with Session(_engine) as db:
        with pytest.raises(CustomerTelegramProofError):
            _accept(db, challenge, 10001, "event-1", "b" * 64)
        db.rollback()

    with Session(_engine) as db:
        second_event = _accept(db, challenge, 10001, "event-2", payload_hash)
        db.commit()
        assert second_event.verified_telegram_user_id == 10001

    with Session(_engine) as db:
        with pytest.raises(CustomerTelegramLoginRequestConflictError):
            _accept(db, challenge, 20002, "event-3", payload_hash)
        db.rollback()
        request = db.scalar(
            select(CustomerTelegramLoginRequest).where(
                CustomerTelegramLoginRequest.challenge_hash
                == hashlib.sha256(challenge.encode()).hexdigest()
            )
        )
        assert request.verified_telegram_user_id == 10001

    with Session(_engine) as db:
        with pytest.raises(Exception):
            _accept(db, "unknown-challenge", 30003, "event-rollback", payload_hash)
        db.rollback()
        assert db.scalar(
            select(CustomerTelegramProofEvent).where(
                CustomerTelegramProofEvent.event_id_hash
                == _event_hash("event-rollback")
            )
        ) is None

    with Session(_engine) as db:
        events = db.scalars(select(CustomerTelegramProofEvent)).all()
        assert len(events) == 2
        canonical = db.scalar(
            select(CustomerTelegramProofEvent).where(
                CustomerTelegramProofEvent.event_id_hash == _event_hash("event-1")
            )
        )
        assert canonical.payload_hash == payload_hash


def test_concurrent_same_event_has_one_canonical_replay_row():
    _configure()
    challenge = _new_request()
    barrier = threading.Barrier(2)
    outcomes: list[str] = []
    lock = threading.Lock()

    def worker() -> None:
        with Session(_engine) as db:
            barrier.wait(timeout=30)
            try:
                _accept(db, challenge, 40004, "event-concurrent", "c" * 64)
                db.commit()
                outcome = "accepted"
            except CustomerTelegramProofError:
                db.rollback()
                outcome = "replay-conflict"
            with lock:
                outcomes.append(outcome)

    threads = [threading.Thread(target=worker) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)

    assert len(outcomes) == 2
    assert outcomes == ["accepted", "accepted"]
    with Session(_engine) as db:
        events = db.scalars(
            select(CustomerTelegramProofEvent).where(
                CustomerTelegramProofEvent.event_id_hash
                == _event_hash("event-concurrent")
            )
        ).all()
        assert len(events) == 1
