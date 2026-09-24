"""Commerce payment webhook PostgreSQL concurrency test (COM-009).

Gated behind ``COMMERCE_PAYMENT_WEBHOOK_POSTGRES_TEST=1`` with an explicit
disposable local test database. Fail-closed: anything that is not an
unquestionably local test database refuses to run before any socket is
opened.

Covers the COM-009 concurrency guarantee:

  - two threads delivering the *same* signed DOKU notification at the same
    time (identical authenticated ``Request-Id``) -> exactly one state
    transition, one durable event row, the loser acknowledged as a duplicate;
  - two threads delivering the same SUCCESS for the same payment with two
    *different* provider event identities -> still one effective transition
    (the second is an idempotent no-op) with two audit rows.

Cleans up only the fixture rows it created (``pgwebhook-<pid>-`` request_id
prefix). Creates tables with ``checkfirst=True`` and never drops anything.
"""

import os
import threading

import pytest

if os.getenv("COMMERCE_PAYMENT_WEBHOOK_POSTGRES_TEST") != "1":
    pytest.skip(
        "Commerce payment webhook PostgreSQL tests require "
        "COMMERCE_PAYMENT_WEBHOOK_POSTGRES_TEST=1",
        allow_module_level=True,
    )

if os.getenv("APP_ENV") != "test":
    raise RuntimeError("APP_ENV harus persis 'test'.")

from urllib.parse import urlsplit  # noqa: E402

from sqlalchemy import create_engine, select  # noqa: E402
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
    CommercePaymentStatus,
    CommercePaymentWebhookEvent,
    CommercePaymentWebhookOutcome,
    CommercePurchase,
    Customer,
    Product,
    ProductOffer,
    ProductPlan,
    RentalEntitlement,
)
from app.services import commerce_order_service as order_service  # noqa: E402
from app.services import commerce_payment_service as payment_service  # noqa: E402
from app.services.commerce_payment_providers import (  # noqa: E402
    PaymentProviderRequest,
    ProviderPaymentResult,
    get_payment_provider,
    register_payment_provider,
)
from app.services.commerce_payment_webhook_service import (  # noqa: E402
    ProviderWebhookEvent,
    ProviderWebhookReason,
    process_provider_webhook,
)
from app.services.doku_checkout_notification import (  # noqa: E402
    DOKU_NOTIFICATION_PROVIDER_CODE,
)

PREFIX = f"pgwebhook-{os.getpid()}-"
CUSTOMER_TELEGRAM_ID = 8888000000 + (os.getpid() % 100000)
AMOUNT = 45_000

# Seed values must be unique per call: several tests run in ONE pytest
# process, and customers.telegram_user_id / products.slug are unique.
_counter = [0]

OWNER = AdminUser(
    id=9101,
    username="pgwebhook-owner",
    password_hash="fake",
    role=AdminRole.OWNER,
    is_active=True,
)


class _FakeDOKUProvider:
    provider_code = DOKU_NOTIFICATION_PROVIDER_CODE

    def request_payment(
        self, request: PaymentProviderRequest
    ) -> ProviderPaymentResult:
        return ProviderPaymentResult(
            provider_payment_id=request.payment_reference,
            status="PENDING",
            expires_at=request.expires_at,
        )


def _ensure_provider() -> None:
    if get_payment_provider(DOKU_NOTIFICATION_PROVIDER_CODE) is None:
        register_payment_provider(_FakeDOKUProvider())


def _engine():
    return create_engine(_database_url, pool_size=5, max_overflow=5)


def _seed_payment(engine) -> int:
    _counter[0] += 1
    nth = _counter[0]
    with Session(engine) as db:
        db.merge(OWNER)
        db.commit()
        customer = Customer(telegram_user_id=CUSTOMER_TELEGRAM_ID + nth)
        db.add(customer)
        db.flush()
        product = Product(
            slug=f"{PREFIX}widget-{nth}", name="pgwebhook", description=None
        )
        db.add(product)
        db.flush()
        plan = ProductPlan(
            product_id=product.id,
            code="STD",
            slug=f"std-{nth}",
            name="Standard",
            description=None,
            sort_order=0,
        )
        db.add(plan)
        db.flush()
        offer = ProductOffer(
            plan_id=plan.id,
            slug=f"{PREFIX}offer-{nth}",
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
            request_id=f"{PREFIX}order-{nth}",
            items=[
                {
                    "product_id": product.id,
                    "plan_id": plan.id,
                    "offer_id": offer.id,
                    "quantity": 1,
                    "unit_amount": AMOUNT,
                }
            ],
        )
        order, _ = order_service.submit_order(db=db, owner=OWNER, order=order)
        payment, _ = payment_service.prepare_payment(
            db=db,
            owner=OWNER,
            order=order,
            request_id=f"{PREFIX}payment-{nth}",
            provider_code=DOKU_NOTIFICATION_PROVIDER_CODE,
        )
        assert payment.status is CommercePaymentStatus.PENDING
        assert payment.amount == AMOUNT
        return payment.id


def _event(payment_reference: str, event_id: str) -> ProviderWebhookEvent:
    return ProviderWebhookEvent(
        provider_code=DOKU_NOTIFICATION_PROVIDER_CODE,
        provider_event_id=event_id,
        provider_reference=payment_reference,
        status="PAID",
        raw_status="SUCCESS",
        amount=AMOUNT,
        provider_timestamp="2026-09-23T02:00:00Z",
    )


def _cleanup(engine) -> None:
    with Session(engine) as db:
        payments = list(
            db.scalars(
                select(CommercePayment).where(
                    CommercePayment.request_id.like(f"{PREFIX}%")
                )
            ).all()
        )
        payment_ids = [payment.id for payment in payments]
        payment_refs = [payment.payment_reference for payment in payments]
        order_ids = [payment.order_id for payment in payments]
        purchases = (
            list(
                db.scalars(
                    select(CommercePurchase).where(
                        CommercePurchase.order_id.in_(order_ids)
                    )
                ).all()
            )
            if order_ids
            else []
        )
        purchase_ids = [purchase.id for purchase in purchases]
        entitlements = (
            list(
                db.scalars(
                    select(RentalEntitlement).where(
                        RentalEntitlement.purchase_id.in_(purchase_ids)
                    )
                ).all()
            )
            if purchase_ids
            else []
        )
        audit_resource_ids = payment_refs + [
            purchase.purchase_reference for purchase in purchases
        ] + [
            entitlement.entitlement_reference for entitlement in entitlements
        ]
        for entitlement in entitlements:
            db.delete(entitlement)
        db.flush()
        for purchase in purchases:
            db.delete(purchase)
        db.flush()
        if payment_ids:
            events = list(
                db.scalars(
                    select(CommercePaymentWebhookEvent).where(
                        CommercePaymentWebhookEvent.payment_id.in_(payment_ids)
                    )
                ).all()
            )
            for event in events:
                db.delete(event)
        db.flush()
        for payment in payments:
            db.delete(payment)
        orders = list(
            db.scalars(
                select(CommerceOrder).where(
                    CommerceOrder.request_id.like(f"{PREFIX}%")
                )
            ).all()
        )
        for order in orders:
            db.delete(order)
        if audit_resource_ids:
            from app.models import AuditLog

            audits = list(
                db.scalars(
                    select(AuditLog).where(
                        AuditLog.resource_id.in_(audit_resource_ids)
                    )
                ).all()
            )
            for audit in audits:
                db.delete(audit)
        db.commit()


def _deliver(
    engine, payment_id: int, tag: str, event_id: str, barrier, outcomes
) -> None:
    with Session(engine) as db:
        payment = db.get(CommercePayment, payment_id)
        reference = payment.payment_reference
        barrier.wait(timeout=30)
        try:
            result = process_provider_webhook(
                db, event=_event(reference, event_id)
            )
            # Keyed by THREAD TAG, never by event id: both threads share one
            # identical provider event id by design (that is the duplicate).
            outcomes[tag] = result.reason.value
        except Exception as exc:  # fail loudly, never silent
            outcomes[tag] = f"error:{type(exc).__name__}"


def test_concurrent_duplicate_delivers_one_transition() -> None:
    _ensure_provider()
    engine = _engine()
    try:
        Base.metadata.create_all(engine, checkfirst=True)
        payment_id = _seed_payment(engine)

        barrier = threading.Barrier(2)
        outcomes: dict[str, str] = {}
        # Identical authenticated provider event identity from both threads.
        threads = [
            threading.Thread(
                target=_deliver,
                args=(
                    engine,
                    payment_id,
                    f"thread-{index}",
                    "same-provider-event",
                    barrier,
                    outcomes,
                ),
            )
            for index in range(2)
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=60)

        with Session(engine) as db:
            payment = db.get(CommercePayment, payment_id)
            rows = list(
                db.scalars(
                    select(CommercePaymentWebhookEvent).where(
                        CommercePaymentWebhookEvent.payment_id == payment_id
                    )
                ).all()
            )

        assert sorted(outcomes.values()) == sorted(
            [
                ProviderWebhookReason.APPLIED.value,
                ProviderWebhookReason.DUPLICATE.value,
            ]
        ), outcomes
        assert payment.status is CommercePaymentStatus.PAID
        assert payment.paid_at is not None
        assert len(rows) == 1
        assert rows[0].outcome is CommercePaymentWebhookOutcome.APPLIED
        assert rows[0].provider_event_id == "same-provider-event"
    finally:
        try:
            _cleanup(engine)
        finally:
            engine.dispose()


def test_concurrent_distinct_successes_apply_one_transition() -> None:
    _ensure_provider()
    engine = _engine()
    try:
        Base.metadata.create_all(engine, checkfirst=True)
        payment_id = _seed_payment(engine)

        barrier = threading.Barrier(2)
        outcomes: dict[str, str] = {}
        threads = [
            threading.Thread(
                target=_deliver,
                args=(
                    engine,
                    payment_id,
                    f"thread-{index}",
                    f"{PREFIX}distinct-{index}",
                    barrier,
                    outcomes,
                ),
            )
            for index in range(2)
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=60)

        with Session(engine) as db:
            payment = db.get(CommercePayment, payment_id)
            rows = list(
                db.scalars(
                    select(CommercePaymentWebhookEvent).where(
                        CommercePaymentWebhookEvent.payment_id == payment_id
                    )
                ).all()
            )

        assert sorted(outcomes.values()) == sorted(
            [
                ProviderWebhookReason.APPLIED.value,
                ProviderWebhookReason.NOOP.value,
            ]
        ), outcomes
        assert payment.status is CommercePaymentStatus.PAID
        assert payment.paid_at is not None
        assert len(rows) == 2
        assert sorted(row.outcome for row in rows) == sorted(
            [
                CommercePaymentWebhookOutcome.APPLIED,
                CommercePaymentWebhookOutcome.NOOP,
            ]
        )
    finally:
        try:
            _cleanup(engine)
        finally:
            engine.dispose()
