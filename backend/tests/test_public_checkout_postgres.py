"""PostgreSQL race proof for COM-010 public checkout.

Opt-in only. The guard accepts a loopback database whose name visibly ends in
``_test`` and refuses known production-like names before opening a socket.
"""

import os
import threading
from urllib.parse import urlsplit

import pytest

if os.getenv("COMMERCE_PUBLIC_CHECKOUT_POSTGRES_TEST") != "1":
    pytest.skip(
        "Public checkout PostgreSQL test requires explicit opt-in.",
        allow_module_level=True,
    )
if os.getenv("APP_ENV") != "test":
    raise RuntimeError("APP_ENV harus persis 'test'.")

from sqlalchemy import create_engine, func, select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.models import (  # noqa: E402
    CommerceOrder,
    CommercePayment,
    Customer,
    Product,
    ProductOffer,
    ProductPlan,
)
from app.services.commerce_payment_providers import (  # noqa: E402
    PaymentProviderRequest,
    ProviderPaymentResult,
)
from app.services.doku_checkout_sandbox_adapter import DOKU_PROVIDER_CODE  # noqa: E402
from app.services.public_checkout_service import create_public_checkout  # noqa: E402


DATABASE_URL = os.getenv("DATABASE_URL", "")
parts = urlsplit(DATABASE_URL.replace("postgresql+psycopg", "http", 1))
database_name = parts.path.lstrip("/").lower()
if not DATABASE_URL.startswith("postgresql+psycopg"):
    raise RuntimeError("DATABASE_URL harus memakai postgresql+psycopg.")
if parts.hostname not in {"127.0.0.1", "localhost", "::1"}:
    raise RuntimeError("PostgreSQL checkout test hanya boleh loopback.")
if not database_name.endswith("_test"):
    raise RuntimeError("Database checkout harus bernama *_test.")
if any(fragment in database_name for fragment in ("prod", "live", "staging", "viralinmas_dev")):
    raise RuntimeError("Database checkout terlihat non-disposable.")


class CountingDOKUProvider:
    provider_code = DOKU_PROVIDER_CODE

    def __init__(self):
        self.calls = 0
        self.lock = threading.Lock()

    def request_payment(self, request: PaymentProviderRequest) -> ProviderPaymentResult:
        with self.lock:
            self.calls += 1
        return ProviderPaymentResult(
            provider_payment_id=request.payment_reference,
            status="PENDING",
            checkout_url="https://sandbox.doku.com/checkout-link-v2/pg-race",
        )


def test_concurrent_retry_creates_one_order_payment_and_provider_request() -> None:
    engine = create_engine(DATABASE_URL, pool_size=4, max_overflow=2)
    with Session(engine) as db:
        customer = Customer(telegram_user_id=887766550011, is_active=True)
        product = Product(slug="com010-pg-product", name="COM-010 PG")
        db.add_all([customer, product])
        db.flush()
        plan = ProductPlan(
            product_id=product.id,
            code="PG",
            slug="pg",
            name="PG Plan",
            is_active=True,
        )
        db.add(plan)
        db.flush()
        db.add(
            ProductOffer(
                plan_id=plan.id,
                slug="com010-pg-offer",
                name="PG Rental",
                offer_type="rental",
                duration_days=30,
                price=321_000,
                is_active=True,
            )
        )
        db.commit()
        customer_id = customer.id

    provider = CountingDOKUProvider()
    barrier = threading.Barrier(2)
    results: list[tuple[str, str]] = []
    errors: list[Exception] = []

    def run() -> None:
        try:
            with Session(engine) as db:
                customer = db.get(Customer, customer_id)
                barrier.wait(timeout=20)
                result = create_public_checkout(
                    db,
                    customer=customer,
                    product_slug="com010-pg-product",
                    offer_slug="com010-pg-offer",
                    request_id="same-public-checkout-request",
                    provider=provider,
                )
                results.append(
                    (result.order.order_reference, result.payment.payment_reference)
                )
        except Exception as exc:  # pragma: no cover - asserted below
            errors.append(exc)

    first = threading.Thread(target=run)
    second = threading.Thread(target=run)
    first.start()
    second.start()
    first.join(timeout=30)
    second.join(timeout=30)

    assert errors == []
    assert len(results) == 2
    assert len(set(results)) == 1
    assert provider.calls == 1
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(CommerceOrder)) == 1
        assert db.scalar(select(func.count()).select_from(CommercePayment)) == 1
    engine.dispose()

