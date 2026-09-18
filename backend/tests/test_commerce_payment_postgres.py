"""Commerce payment PostgreSQL concurrency test (P05).

Gated behind COMMERCE_PAYMENT_POSTGRES_TEST=1 with an explicit disposable
local test database. Fail-closed: anything that is not an unquestionably
local test database refuses to run before any socket is opened.

Covers ONLY the P05 prepare race:

  - two concurrent prepare_payment calls for the same AWAITING_PAYMENT
    order with different request_ids -> exactly one succeeds, the other
    gets PaymentConflictError (max one ACTIVE payment per order).

Cleans up only the fixture rows it created (request_id prefix
``pgpay-<pid>-``). Creates tables with ``checkfirst=True`` and never
drops anything.
"""

import os
import threading

import pytest

if os.getenv("COMMERCE_PAYMENT_POSTGRES_TEST") != "1":
    pytest.skip(
        "Commerce payment PostgreSQL tests require COMMERCE_PAYMENT_POSTGRES_TEST=1",
        allow_module_level=True,
    )

if os.getenv("APP_ENV") != "test":
    raise RuntimeError("APP_ENV harus persis 'test'.")

from urllib.parse import urlsplit  # noqa: E402

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

_database_url = os.getenv("DATABASE_URL", "")  # noqa: E402
if not _database_url.startswith("postgresql+psycopg"):
    raise RuntimeError("DATABASE_URL harus memakai postgresql+psycopg.")

_parts = urlsplit(_database_url.replace("postgresql+psycopg", "http", 1))  # noqa: E402
_host = (_parts.hostname or "")  # noqa: E402
_dbname = (_parts.path or "").lstrip("/")  # noqa: E402
if _host not in ("127.0.0.1", "::1", "localhost"):
    raise RuntimeError(f"PostgreSQL test hanya boleh loopback, got {_host!r}.")
lowered = _dbname.lower()
if "test" not in lowered and "ci" not in lowered:
    raise RuntimeError(f"Database {_dbname!r} tidak terlihat seperti database test.")
for _frag in ("prod", "live", "staging", "master"):
    if _frag in lowered:
        raise RuntimeError(f"Database {_dbname!r} terlihat production. Ditolak.")

from app.models import (  # noqa: E402
    AdminRole,
    AdminUser,
    Base,
    CommerceOrder,
    CommercePayment,
    Customer,
    Product,
    ProductOffer,
    ProductPlan,
)
from app.services import commerce_order_service as order_service  # noqa: E402
from app.services import commerce_payment_service as payment_service  # noqa: E402

PREFIX = f"pgpay-{os.getpid()}-"
CUSTOMER_TELEGRAM_ID = 7888000000 + (os.getpid() % 100000)

OWNER = AdminUser(
    id=6001,
    username="pgpay-owner",
    password_hash="fake",
    role=AdminRole.OWNER,
    is_active=True,
)


def _engine():
    return create_engine(_database_url, pool_size=5, max_overflow=5)


def test_concurrent_prepare_exactly_one_wins() -> None:
    engine = _engine()
    try:
        Base.metadata.create_all(engine, checkfirst=True)
        with Session(engine) as db:
            owner = db.merge(OWNER)
            db.commit()
            customer = Customer(telegram_user_id=CUSTOMER_TELEGRAM_ID)
            db.add(customer)
            db.flush()
            product = Product(
                slug=f"{PREFIX}widget", name="pgpay", description=None
            )
            db.add(product)
            db.flush()
            plan = ProductPlan(
                product_id=product.id,
                code="STD",
                slug="std",
                name="Standard",
                description=None,
                sort_order=0,
            )
            db.add(plan)
            db.flush()
            offer = ProductOffer(
                plan_id=plan.id,
                slug=f"{PREFIX}offer",
                name="Rental",
                offer_type="rental",
                duration_days=30,
            )
            db.add(offer)
            db.commit()

            order, _ = order_service.create_order(
                db=db,
                owner=OWNER,
                customer_id=customer.id,
                request_id=f"{PREFIX}order",
                items=[
                    {
                        "product_id": product.id,
                        "plan_id": plan.id,
                        "offer_id": offer.id,
                        "quantity": 1,
                        "unit_amount": 100000,
                    }
                ],
            )
            order, _ = order_service.submit_order(db=db, owner=OWNER, order=order)
            order_id = order.id

        barrier = threading.Barrier(2)
        outcomes: dict[str, str] = {}

        def _attempt(tag: str) -> None:
            with Session(engine) as db:
                order = db.get(CommerceOrder, order_id)
                barrier.wait(timeout=30)
                try:
                    payment, _ = payment_service.prepare_payment(
                        db=db,
                        owner=OWNER,
                        order=order,
                        request_id=f"{PREFIX}{tag}",
                    )
                    outcomes[tag] = f"ok:{payment.payment_reference}"
                except payment_service.PaymentConflictError:
                    outcomes[tag] = "conflict"
                except Exception as exc:  # fail loudly, never silent
                    outcomes[tag] = f"error:{type(exc).__name__}"

        first = threading.Thread(target=_attempt, args=("a",))
        second = threading.Thread(target=_attempt, args=("b",))
        first.start()
        second.start()
        first.join(timeout=60)
        second.join(timeout=60)

        values = list(outcomes.values())
        assert sum(value.startswith("ok:PAY-") for value in values) == 1
        assert values.count("conflict") == 1

        with Session(engine) as db:
            rows = (
                db.query(CommercePayment)
                .filter(CommercePayment.request_id.like(f"{PREFIX}%"))
                .all()
            )
            assert len(rows) == 1
    finally:
        try:
            with Session(engine) as db:
                for payment in (
                    db.query(CommercePayment)
                    .filter(CommercePayment.request_id.like(f"{PREFIX}%"))
                    .all()
                ):
                    db.delete(payment)
                for order in (
                    db.query(CommerceOrder)
                    .filter(CommerceOrder.request_id.like(f"{PREFIX}%"))
                    .all()
                ):
                    db.delete(order)
                db.commit()
        finally:
            engine.dispose()
