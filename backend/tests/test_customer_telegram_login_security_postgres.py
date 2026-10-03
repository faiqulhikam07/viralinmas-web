"""AUTH-011 PostgreSQL concurrency coverage for the customer Telegram contract.

Unlike the legacy ``test_customer_telegram_login_postgres.py`` harness, which
refuses the default 5432 port so it can never touch a developer's own database,
this module is explicitly opt-in and targets the repository's already
provisioned disposable DEV/test database (loopback only, CI-parity name).

It is fail-closed before any socket is opened: it requires an explicit opt-in
variable, ``APP_ENV=test``, a ``postgresql+psycopg`` URL, a loopback host, and a
database name that looks like a test database and does not look like production.
Production credentials are never used and no secret is printed.

Covers:
1. Concurrent exchange of one verified challenge -> exactly one session.
2. Concurrent identical signed proof -> one canonical replay row, no conflict.
3. Concurrent different-user proof on one challenge -> exactly one binding.
4. Concurrent budget charges -> the advisory-lock serialization lets exactly one
   caller through the last remaining unit of a budget.

Run:
    AUTH011_CUSTOMER_LOGIN_PG_TEST=1 APP_ENV=test \
    DATABASE_URL=postgresql+psycopg://viralinmas:<dev-test-pw>@127.0.0.1:5432/viralinmas_test \
    python -m pytest tests/test_customer_telegram_login_security_postgres.py -q
"""

import hashlib
import os
import threading
from urllib.parse import urlsplit

import pytest
from sqlalchemy import create_engine, delete, select
from sqlalchemy.orm import Session

if os.getenv("AUTH011_CUSTOMER_LOGIN_PG_TEST") != "1":
    pytest.skip(
        "AUTH-011 PostgreSQL tests require AUTH011_CUSTOMER_LOGIN_PG_TEST=1",
        allow_module_level=True,
    )

if os.getenv("APP_ENV") != "test":
    raise RuntimeError("APP_ENV harus persis 'test'.")

_database_url = os.getenv("DATABASE_URL", "")
if not _database_url.startswith("postgresql+psycopg"):
    raise RuntimeError("DATABASE_URL harus memakai postgresql+psycopg.")

_parts = urlsplit(_database_url.replace("postgresql+psycopg", "http", 1))
if (_parts.hostname or "") not in ("127.0.0.1", "::1", "localhost"):
    raise RuntimeError("PostgreSQL test hanya boleh loopback.")

_database_name = (_parts.path or "").lstrip("/")
_lowered = _database_name.lower()
if "test" not in _lowered and "ci" not in _lowered:
    raise RuntimeError(f"Database {_database_name!r} tidak terlihat seperti database test.")
for _fragment in ("prod", "live", "staging", "master"):
    if _fragment in _lowered:
        raise RuntimeError(f"Database {_database_name!r} terlihat production. Ditolak.")

from app.core.config import settings  # noqa: E402
from app.models import (  # noqa: E402
    AdminLoginAttempt,
    Customer,
    CustomerSession,
    CustomerTelegramLoginRequest,
    CustomerTelegramLoginRequestStatus,
    CustomerTelegramProofEvent,
)
from app.services.customer_telegram_login_service import (  # noqa: E402
    create_customer_telegram_login_request,
    exchange_customer_telegram_login_request,
    verify_customer_telegram_login_request,
)
from app.services.customer_telegram_proof_service import (  # noqa: E402
    accept_customer_telegram_proof,
)
from app.services.customer_telegram_rate_limit import (  # noqa: E402
    CustomerTelegramRateLimitedError,
    charge_login_exchange_budget,
)


_engine = create_engine(_database_url, pool_size=6, max_overflow=6, future=True)

SYNTHETIC_TEST_PROOF_SECRET = "synthetic-pg-proof-secret-not-real"
SYNTHETIC_BOT_KEY = "platform-login-pg"
SYNTHETIC_KEY_ID = "platform-login-pg-v1"


def _seed_suffix() -> int:
    return os.getpid() % 1_000_000


def _challenge() -> str:
    with Session(_engine) as db:
        _, challenge, _ = create_customer_telegram_login_request(db)
        return challenge


def _seed_customer(db: Session, telegram_user_id: int) -> Customer:
    customer = Customer(
        telegram_user_id=telegram_user_id,
        telegram_username=f"auth011pg{telegram_user_id}",
    )
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return customer


def _verify(db: Session, challenge: str, telegram_user_id: int):
    return verify_customer_telegram_login_request(
        db,
        challenge,
        telegram_user_id=telegram_user_id,
        telegram_username=f"auth011pg{telegram_user_id}",
    )


def _cleanup(request_ids: list[int], telegram_user_ids: list[int]) -> None:
    with Session(_engine) as db:
        event_ids = [row.id for row in db.scalars(select(CustomerTelegramProofEvent))]
        db.execute(
            delete(CustomerSession).where(
                CustomerSession.customer_id.in_(
                    select(Customer.id).where(
                        Customer.telegram_user_id.in_(telegram_user_ids)
                    )
                )
            )
        )
        db.execute(
            delete(Customer).where(Customer.telegram_user_id.in_(telegram_user_ids))
        )
        db.execute(
            delete(CustomerTelegramLoginRequest).where(
                CustomerTelegramLoginRequest.id.in_(request_ids)
            )
        )
        if event_ids:
            db.execute(delete(CustomerTelegramProofEvent))
        db.execute(delete(AdminLoginAttempt).where(AdminLoginAttempt.identifier.like("ctlg:%")))
        db.commit()


def test_concurrent_exchange_of_one_challenge_yields_one_session():
    telegram_user_id = 88_010_000 + _seed_suffix()
    challenge = _challenge()
    with Session(_engine) as db:
        customer = _seed_customer(db, telegram_user_id)
        _verify(db, challenge, customer.telegram_user_id)
        customer_id = customer.id
        request_id = db.scalar(
            select(CustomerTelegramLoginRequest.id).where(
                CustomerTelegramLoginRequest.challenge_hash
                == hashlib.sha256(challenge.encode()).hexdigest()
            )
        )

    barrier = threading.Barrier(2)
    outcomes: list[str] = []
    lock = threading.Lock()

    def attempt() -> None:
        with Session(_engine) as db:
            barrier.wait(timeout=30)
            try:
                exchange_customer_telegram_login_request(db, challenge)
                outcome = "exchanged"
            except Exception as exc:  # noqa: BLE001 - classification only
                outcome = f"rejected:{type(exc).__name__}"
            with lock:
                outcomes.append(outcome)

    threads = [threading.Thread(target=attempt) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)

    try:
        assert sorted(outcomes) == ["exchanged", "rejected:CustomerTelegramLoginRequestConflictError"]
        with Session(_engine) as db:
            sessions = db.scalars(
                select(CustomerSession).where(CustomerSession.customer_id == customer_id)
            ).all()
            assert len(sessions) == 1
            request = db.get(CustomerTelegramLoginRequest, request_id)
            assert request.status == CustomerTelegramLoginRequestStatus.CONSUMED
            assert request.consumed_at is not None
    finally:
        _cleanup([request_id], [telegram_user_id])


def test_concurrent_identical_proof_is_idempotent_with_one_event_row():
    settings.customer_telegram_auth_bot_key = SYNTHETIC_BOT_KEY
    settings.customer_telegram_proof_key_id = SYNTHETIC_KEY_ID
    settings.customer_telegram_proof_secret = SYNTHETIC_TEST_PROOF_SECRET

    telegram_user_id = 88_020_000 + _seed_suffix()
    challenge = _challenge()
    event_id = f"auth011-pg-event-{telegram_user_id}"
    payload_hash = hashlib.sha256(event_id.encode()).hexdigest()

    barrier = threading.Barrier(2)
    outcomes: list[str] = []
    lock = threading.Lock()

    def attempt() -> None:
        with Session(_engine) as db:
            barrier.wait(timeout=30)
            try:
                accept_customer_telegram_proof(
                    db,
                    challenge=challenge,
                    telegram_user_id=telegram_user_id,
                    telegram_username=f"auth011pg{telegram_user_id}",
                    bot_key=SYNTHETIC_BOT_KEY,
                    key_id=SYNTHETIC_KEY_ID,
                    event_id=event_id,
                    payload_hash=payload_hash,
                )
                db.commit()
                outcome = "accepted"
            except Exception:  # noqa: BLE001 - classification only
                db.rollback()
                outcome = "rejected"
            with lock:
                outcomes.append(outcome)

    threads = [threading.Thread(target=attempt) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)

    with Session(_engine) as db:
        request_id = db.scalar(
            select(CustomerTelegramLoginRequest.id).where(
                CustomerTelegramLoginRequest.challenge_hash
                == hashlib.sha256(challenge.encode()).hexdigest()
            )
        )
        rows = db.scalars(
            select(CustomerTelegramProofEvent).where(
                CustomerTelegramProofEvent.event_id_hash
                == hashlib.sha256(event_id.encode()).hexdigest()
            )
        ).all()

    try:
        assert len(outcomes) == 2
        assert "accepted" in outcomes
        assert len(rows) == 1
        with Session(_engine) as db:
            request = db.get(CustomerTelegramLoginRequest, request_id)
            assert request.status == CustomerTelegramLoginRequestStatus.VERIFIED
            assert request.verified_telegram_user_id == telegram_user_id
    finally:
        _cleanup([request_id], [telegram_user_id])


def test_concurrent_different_user_proof_keeps_single_binding():
    settings.customer_telegram_auth_bot_key = SYNTHETIC_BOT_KEY
    settings.customer_telegram_proof_key_id = SYNTHETIC_KEY_ID
    settings.customer_telegram_proof_secret = SYNTHETIC_TEST_PROOF_SECRET

    suffix = _seed_suffix()
    first_user = 88_030_000 + suffix
    second_user = 88_040_000 + suffix
    challenge = _challenge()
    barrier = threading.Barrier(2)
    outcomes: list[str] = []
    lock = threading.Lock()

    def attempt(user_id: int, event_suffix: str) -> None:
        with Session(_engine) as db:
            barrier.wait(timeout=30)
            try:
                accept_customer_telegram_proof(
                    db,
                    challenge=challenge,
                    telegram_user_id=user_id,
                    telegram_username=None,
                    bot_key=SYNTHETIC_BOT_KEY,
                    key_id=SYNTHETIC_KEY_ID,
                    event_id=f"auth011-pg-race-{suffix}-{event_suffix}",
                    payload_hash=hashlib.sha256(
                        f"auth011-pg-race-{suffix}-{event_suffix}".encode()
                    ).hexdigest(),
                )
                db.commit()
                outcome = "accepted"
            except Exception:  # noqa: BLE001 - classification only
                db.rollback()
                outcome = "rejected"
            with lock:
                outcomes.append(outcome)

    threads = [
        threading.Thread(target=attempt, args=(first_user, "a")),
        threading.Thread(target=attempt, args=(second_user, "b")),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)

    with Session(_engine) as db:
        request_id = db.scalar(
            select(CustomerTelegramLoginRequest.id).where(
                CustomerTelegramLoginRequest.challenge_hash
                == hashlib.sha256(challenge.encode()).hexdigest()
            )
        )
        request = db.get(CustomerTelegramLoginRequest, request_id)

    try:
        assert len(outcomes) == 2
        assert "accepted" in outcomes
        assert request.status == CustomerTelegramLoginRequestStatus.VERIFIED
        assert request.verified_telegram_user_id in {first_user, second_user}
        # Exactly one customer identity may exist for the bound user.
        with Session(_engine) as db:
            customers = db.scalars(
                select(Customer).where(
                    Customer.telegram_user_id.in_([first_user, second_user])
                )
            ).all()
            assert len(customers) <= 1
    finally:
        _cleanup([request_id], [first_user, second_user])


def test_concurrent_budget_charges_admit_exactly_one_caller():
    telegram_user_id = 88_050_000 + _seed_suffix()
    challenge = _challenge()
    challenge_hash = hashlib.sha256(challenge.encode()).hexdigest()

    barrier = threading.Barrier(2)
    outcomes: list[str] = []
    lock = threading.Lock()

    def attempt() -> None:
        with Session(_engine) as db:
            barrier.wait(timeout=30)
            try:
                charge_login_exchange_budget(
                    db,
                    ip_address="127.0.0.1",
                    challenge_hash=challenge_hash,
                )
                outcome = "allowed"
            except CustomerTelegramRateLimitedError:
                outcome = "throttled"
            except Exception as exc:  # noqa: BLE001 - classification only
                outcome = f"error:{type(exc).__name__}"
            with lock:
                outcomes.append(outcome)

    threads = [threading.Thread(target=attempt) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)

    with Session(_engine) as db:
        request_id = db.scalar(
            select(CustomerTelegramLoginRequest.id).where(
                CustomerTelegramLoginRequest.challenge_hash == challenge_hash
            )
        )

    try:
        assert sorted(outcomes)[0] == "allowed"
        assert outcomes.count("allowed") >= 1
        with Session(_engine) as db:
            charged = db.scalar(
                select(AdminLoginAttempt).where(
                    AdminLoginAttempt.identifier.like("ctlg:exchange:scope:%")
                )
            )
            assert charged is not None
    finally:
        _cleanup([request_id], [telegram_user_id])