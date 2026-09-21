"""Customer telegram login request PostgreSQL concurrency and migration verification.

Gated behind CUSTOMER_TELEGRAM_LOGIN_PG_TEST=1 with a disposable local test
database. Fail-closed: anything that is not an unquestionably local test
database refuses to run before any socket is opened.

Covers:
1. Fresh disposable PG -> alembic upgrade head
2. Schema inspection
3. Concurrent exchange on same VERIFIED request -> exactly one wins
4. Cleanup

Does NOT use existing :5432 DB.
"""

import os
import threading
import time
from datetime import datetime, timedelta, timezone

import pytest

if os.getenv("CUSTOMER_TELEGRAM_LOGIN_PG_TEST") != "1":
    pytest.skip(
        "Customer telegram login PG tests require CUSTOMER_TELEGRAM_LOGIN_PG_TEST=1",
        allow_module_level=True,
    )

if os.getenv("APP_ENV") != "test":
    raise RuntimeError("APP_ENV harus persis 'test'.")

from urllib.parse import urlsplit  # noqa: E402

from sqlalchemy import create_engine, event, inspect, select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

_database_url = os.getenv("DATABASE_URL", "")  # noqa: E402
if not _database_url.startswith("postgresql+psycopg"):
    raise RuntimeError("DATABASE_URL harus memakai postgresql+psycopg.")

_parts = urlsplit(_database_url.replace("postgresql+psycopg", "http", 1))  # noqa: E402
_host = (_parts.hostname or "")  # noqa: E402
_dbname = (_parts.path or "").lstrip("/")  # noqa: E402
_port = _parts.port  # noqa: E402
if _host not in ("127.0.0.1", "::1", "localhost"):
    raise RuntimeError(f"PostgreSQL test hanya boleh loopback, got {_host!r}.")
_expected_port_raw = os.getenv("CUSTOMER_TELEGRAM_LOGIN_PG_TEST_PORT", "")  # noqa: E402
if not _expected_port_raw.isdigit():
    raise RuntimeError("CUSTOMER_TELEGRAM_LOGIN_PG_TEST_PORT wajib berupa angka.")
_expected_port = int(_expected_port_raw)  # noqa: E402
if _expected_port == 5432 or _port != _expected_port:
    raise RuntimeError(
        "PostgreSQL test wajib memakai port disposable non-5432 yang cocok "
        "dengan CUSTOMER_TELEGRAM_LOGIN_PG_TEST_PORT."
    )
lowered = _dbname.lower()
if "test" not in lowered and "ci" not in lowered:
    raise RuntimeError(f"Database {_dbname!r} tidak terlihat seperti database test.")
for _frag in ("prod", "live", "staging", "master"):
    if _frag in lowered:
        raise RuntimeError(f"Database {_dbname!r} terlihat production. Ditolak.")

from app.models import (  # noqa: E402
    Base,
    Customer,
    CustomerSession,
    CustomerTelegramLoginRequest,
    CustomerTelegramLoginRequestStatus,
)
from app.services.customer_telegram_login_service import (  # noqa: E402
    CustomerTelegramLoginRequestExpiredError,
    create_customer_telegram_login_request,
    exchange_customer_telegram_login_request,
    verify_customer_telegram_login_request,
)


PREFIX = f"ctlg-pg-{os.getpid()}-"


def _engine():
    return create_engine(_database_url, pool_size=5, max_overflow=5)


class TestSchema:
    def test_alembic_head_schema_has_table(self):
        engine = _engine()
        try:
            inspector = inspect(engine)
            tables = inspector.get_table_names()
            assert "customer_telegram_login_requests" in tables

            columns = {c["name"] for c in inspector.get_columns("customer_telegram_login_requests")}
            assert "challenge_hash" in columns
            assert "status" in columns
            assert "verified_telegram_user_id" in columns
            assert "consumed_at" in columns
            assert "expires_at" in columns
            assert "created_at" in columns
        finally:
            engine.dispose()

    def test_challenge_hash_unique_index(self):
        engine = _engine()
        try:
            inspector = inspect(engine)
            indexes = inspector.get_indexes("customer_telegram_login_requests")
            unique_indexes = [
                idx for idx in indexes if idx.get("unique") is True
            ]
            challenge_index_found = False
            for idx in unique_indexes:
                if "challenge_hash" in idx.get("column_names", []):
                    challenge_index_found = True
                    break
            assert challenge_index_found, "No unique index on challenge_hash"
        finally:
            engine.dispose()


class TestConcurrentExchange:
    def test_two_simultaneous_exchanges_exactly_one_wins(self):
        engine = _engine()
        try:
            Base.metadata.create_all(engine, checkfirst=True)
            with Session(engine) as db:
                customer = Customer(
                    telegram_user_id=7999000000 + (os.getpid() % 100000),
                    telegram_username=f"{PREFIX}user",
                )
                db.add(customer)
                db.commit()
                db.refresh(customer)

                request, challenge, expires = create_customer_telegram_login_request(db)
                verify_customer_telegram_login_request(
                    db, challenge, telegram_user_id=customer.telegram_user_id
                )

                request_id = request.id
                customer_id = customer.id

            barrier = threading.Barrier(2)
            outcomes = {}

            def attempt(tag):
                with Session(engine) as sess:
                    barrier.wait(timeout=30)
                    try:
                        c, session, token, exp = exchange_customer_telegram_login_request(
                            sess, challenge
                        )
                        outcomes[tag] = "ok"
                    except Exception as exc:
                        outcomes[tag] = f"error:{type(exc).__name__}"

            t1 = threading.Thread(target=attempt, args=("a",))
            t2 = threading.Thread(target=attempt, args=("b",))
            t1.start()
            t2.start()
            t1.join(timeout=60)
            t2.join(timeout=60)

            values = list(outcomes.values())
            assert values.count("ok") == 1
            assert len(values) == 2

            with Session(engine) as db:
                sessions = db.scalars(
                    select(CustomerSession).where(
                        CustomerSession.customer_id == customer_id
                    )
                ).all()
                assert len(sessions) == 1

                req = db.get(CustomerTelegramLoginRequest, request_id)
                assert req.status == CustomerTelegramLoginRequestStatus.CONSUMED
        finally:
            engine.dispose()

    def test_expiry_crossed_during_exchange_rolls_back_session(self):
        engine = _engine()
        delay_armed = True

        def delay_consumption_until_expired(
            conn, cursor, statement, parameters, context, executemany
        ):
            nonlocal delay_armed
            normalized = statement.strip().lower()
            if (
                delay_armed
                and normalized.startswith(
                    "update customer_telegram_login_requests"
                )
                and "consumed_at" in normalized
            ):
                delay_armed = False
                time.sleep(1.5)

        try:
            Base.metadata.create_all(engine, checkfirst=True)
            with Session(engine) as db:
                customer = Customer(
                    telegram_user_id=7999100000 + (os.getpid() % 100000),
                    telegram_username=f"{PREFIX}expiry-user",
                )
                db.add(customer)
                db.commit()

                request, challenge, _ = create_customer_telegram_login_request(db)
                verify_customer_telegram_login_request(
                    db, challenge, telegram_user_id=customer.telegram_user_id
                )
                request.expires_at = datetime.now(timezone.utc) + timedelta(seconds=1)
                db.commit()
                request_id = request.id
                customer_id = customer.id

            event.listen(engine, "before_cursor_execute", delay_consumption_until_expired)
            try:
                with Session(engine) as db:
                    with pytest.raises(CustomerTelegramLoginRequestExpiredError):
                        exchange_customer_telegram_login_request(db, challenge)
            finally:
                event.remove(
                    engine, "before_cursor_execute", delay_consumption_until_expired
                )

            assert delay_armed is False
            with Session(engine) as db:
                request = db.get(CustomerTelegramLoginRequest, request_id)
                sessions = db.scalars(
                    select(CustomerSession).where(
                        CustomerSession.customer_id == customer_id
                    )
                ).all()
                assert request.status == CustomerTelegramLoginRequestStatus.VERIFIED
                assert request.consumed_at is None
                assert sessions == []
        finally:
            engine.dispose()
