"""Real PostgreSQL concurrency proof for WEB-AUTH-01 rate limiting.

Runs only in APP_ENV=test against a PostgreSQL database whose name clearly
contains "test". It never provisions, drops, or mutates another database.
"""

from __future__ import annotations

import threading
import uuid

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.db.session import engine
from app.models import AdminLoginAttempt
from app.services.auth_service import LOGIN_MAX_FAILED_ATTEMPTS, login_admin


def _postgres_test_environment() -> None:
    url = make_url(settings.database_url)
    if settings.app_env != "test":
        pytest.skip("PostgreSQL auth race proof requires APP_ENV=test")
    if not url.drivername.startswith("postgresql"):
        pytest.skip("PostgreSQL auth race proof requires PostgreSQL")
    if not url.database or "test" not in url.database.casefold():
        pytest.skip("Refusing auth race proof against a non-test database")


def test_concurrent_failed_logins_cannot_bypass_threshold() -> None:
    _postgres_test_environment()

    worker_count = LOGIN_MAX_FAILED_ATTEMPTS + 3
    suffix = uuid.uuid4().hex
    username = f"missing-auth-race-{suffix}"
    ip_address = f"test-ip-{suffix}"
    barrier = threading.Barrier(worker_count)
    errors: list[BaseException] = []
    results: list[object] = []
    lock = threading.Lock()

    SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)

    def worker() -> None:
        try:
            with SessionLocal() as db:
                barrier.wait(timeout=10)
                result = login_admin(
                    db,
                    username=username,
                    password="not-a-real-password",
                    ip_address=ip_address,
                    user_agent="pytest-auth-race",
                )
                with lock:
                    results.append(result)
        except BaseException as exc:  # pragma: no cover - diagnostic capture
            with lock:
                errors.append(exc)

    threads = [threading.Thread(target=worker) for _ in range(worker_count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=20)

    assert not errors
    assert len(results) == worker_count
    assert all(result is None for result in results)

    username_key = username.casefold()
    ip_key = ip_address.casefold()

    with SessionLocal() as db:
        try:
            username_failures = db.scalar(
                select(func.count(AdminLoginAttempt.id)).where(
                    AdminLoginAttempt.identifier == username_key,
                    AdminLoginAttempt.success.is_(False),
                )
            )
            ip_failures = db.scalar(
                select(func.count(AdminLoginAttempt.id)).where(
                    AdminLoginAttempt.identifier == ip_key,
                    AdminLoginAttempt.success.is_(False),
                )
            )

            # Exactly the configured threshold may perform a failed credential
            # attempt. Concurrent callers beyond it must observe the committed
            # threshold after the advisory-lock handoff and add no extra row.
            assert username_failures == LOGIN_MAX_FAILED_ATTEMPTS
            assert ip_failures == LOGIN_MAX_FAILED_ATTEMPTS
        finally:
            db.execute(
                delete(AdminLoginAttempt).where(
                    AdminLoginAttempt.identifier.in_([username_key, ip_key])
                )
            )
            db.commit()
