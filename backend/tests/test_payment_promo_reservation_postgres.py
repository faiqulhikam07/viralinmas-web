"""B04-H focused PostgreSQL quota concurrency verification."""

import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import delete, select
from sqlalchemy.engine import make_url

B04H_MARKER = os.getenv("B04H_POSTGRES_TEST")
if B04H_MARKER != "1":
    pytest.skip(
        "B04H PostgreSQL tests require B04H_POSTGRES_TEST=1",
        allow_module_level=True,
    )

_url = make_url(os.getenv("DATABASE_URL", ""))
_expected_port = int(os.getenv("B04H_POSTGRES_TEST_PORT", "55432"))
_errors: list[str] = []
if os.getenv("APP_ENV") != "test":
    _errors.append("APP_ENV must be exactly test")
if _url.drivername != "postgresql+psycopg":
    _errors.append("DATABASE_URL must use postgresql+psycopg")
if (_url.host, _url.port, _url.database) != (
    "127.0.0.1",
    _expected_port,
    "viralinmas_b04h_test",
):
    _errors.append(
        "DATABASE_URL identity must be "
        f"127.0.0.1:{_expected_port}/viralinmas_b04h_test"
    )
if _errors:
    raise RuntimeError(
        "Unsafe B04-H PostgreSQL test environment: "
        + "; ".join(_errors)
    )

from app.db.session import SessionLocal  # noqa: E402
from app.models import PaymentTransaction, Promo, PromoReservation  # noqa: E402
from app.services.payment_promo_reservation_service import (  # noqa: E402
    PaymentPromoReservationConflictError,
    PaymentPromoUnavailableError,
    reserve_transaction_promo,
)


PROMO_CODE = "B04H-RACE"
TRANSACTION_PREFIX = "B04H-RACE-"


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        session.execute(
            delete(PromoReservation).where(
                PromoReservation.transaction_code.like(
                    TRANSACTION_PREFIX + "%"
                )
            )
        )
        session.execute(
            delete(Promo).where(Promo.kode == PROMO_CODE)
        )
        session.commit()
        yield session
    finally:
        session.rollback()
        session.execute(
            delete(PromoReservation).where(
                PromoReservation.transaction_code.like(
                    TRANSACTION_PREFIX + "%"
                )
            )
        )
        session.execute(
            delete(Promo).where(Promo.kode == PROMO_CODE)
        )
        session.commit()
        session.close()


def test_postgres_serializes_final_quota_slot(db):
    db.add(
        Promo(
            kode=PROMO_CODE,
            kuota=1,
            terpakai=0,
            harga=1000,
            persen=None,
            type="fixed",
            is_active=True,
        )
    )
    db.commit()

    barrier = Barrier(2)

    def attempt(index: int) -> str:
        session = SessionLocal()
        try:
            barrier.wait()
            transaction = PaymentTransaction(
                transaction_code=f"{TRANSACTION_PREFIX}{index}",
                user_id=9000 + index,
            )
            reserve_transaction_promo(
                session,
                transaction=transaction,
                promo_code=PROMO_CODE,
            )
            session.commit()
            return "reserved"
        except (
            PaymentPromoUnavailableError,
            PaymentPromoReservationConflictError,
        ):
            session.rollback()
            return "rejected"
        finally:
            session.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(attempt, (1, 2)))

    assert sorted(outcomes) == ["rejected", "reserved"]
    promo = db.scalar(select(Promo).where(Promo.kode == PROMO_CODE))
    assert promo is not None
    assert promo.terpakai == 1
    assert db.scalar(
        select(PromoReservation.transaction_code).where(
            PromoReservation.promo_code == PROMO_CODE
        )
    ) is not None
