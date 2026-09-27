"""BotInstance rental-link PostgreSQL concurrency proof (R02R).

Gated behind RENTAL_LINK_POSTGRES_TEST=1 with an explicit disposable
local test database. Fail-closed: anything that is not an unquestionably
local test database refuses to run before any socket is opened.

Covers ONLY the rental-link race:

  - two concurrent ensure_instance_for_rental_entitlement calls for the
    same entitlement with the SAME semantic intent (same instance_key,
    definition, release) -> exactly one BotInstance row, exactly one
    entitlement linkage, exactly one link_entitlement audit event, and
    the losing request returns the canonical existing instance with a
    still-usable session (nested-transaction/savepoint recovery, never a
    broad caller-transaction rollback).

Conflicting-intent races (different instance_key/definition/release) are
covered by the SQLite intent-conflict tests; they raise
RentalEntitlementInstanceError and never silently succeed.

Cleans up only the fixture rows it created (PGBI-<pid>- prefix).
Creates tables with ``checkfirst=True`` and never drops anything.
"""

import os
import threading
from datetime import datetime, timedelta, timezone

import pytest

if os.getenv("RENTAL_LINK_POSTGRES_TEST") != "1":
    pytest.skip(
        "Rental-link PostgreSQL tests require RENTAL_LINK_POSTGRES_TEST=1",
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
    AuditLog,
    Base,
    BotDefinition,
    BotDefinitionRelease,
    BotInstance,
    BotInstanceOwnership,
    CommerceOrder,
    CommerceOrderItem,
    CommerceOrderStatus,
    CommercePayment,
    CommercePaymentStatus,
    CommercePurchase,
    CommercePurchaseStatus,
    Customer,
    Product,
    ProductOffer,
    ProductOfferType,
    ProductPlan,
    RentalEntitlement,
    RentalEntitlementStatus,
)
from app.services import bot_instance_service as link_service  # noqa: E402

PREFIX = f"PGBI-{os.getpid()}-"
CUSTOMER_TELEGRAM_ID = 7888100000 + (os.getpid() % 100000)

OWNER = AdminUser(
    id=6003,
    username="pgbi-owner",
    password_hash="fake",
    role=AdminRole.OWNER,
    is_active=True,
)


def _engine():
    return create_engine(_database_url, pool_size=5, max_overflow=5)


def test_concurrent_same_intent_one_canonical_instance() -> None:
    engine = _engine()
    outcome_holder: dict[str, int] = {}
    try:
        Base.metadata.create_all(engine, checkfirst=True)
        with Session(engine) as db:
            owner = db.merge(OWNER)
            db.commit()
            customer = Customer(
                telegram_user_id=CUSTOMER_TELEGRAM_ID,
                telegram_username=f"{PREFIX}cust",
                is_active=True,
            )
            db.add(customer)
            db.flush()
            product = Product(
                slug=f"{PREFIX}rental", name="pgbi rental", description=None
            )
            db.add(product)
            db.flush()
            plan = ProductPlan(
                product_id=product.id,
                code="RENT",
                slug=f"{PREFIX}plan",
                name="Rental Plan",
                is_active=True,
            )
            db.add(plan)
            db.flush()
            offer = ProductOffer(
                plan_id=plan.id,
                slug=f"{PREFIX}offer",
                name="Rental",
                offer_type=ProductOfferType.RENTAL,
                duration_days=30,
                price=175_000,
                is_active=True,
            )
            db.add(offer)
            db.flush()
            paid_at = datetime.now(timezone.utc)
            order = CommerceOrder(
                order_reference=f"{PREFIX}order",
                customer_id=customer.id,
                status=CommerceOrderStatus.PAID,
                currency="IDR",
                subtotal_amount=175_000,
                total_amount=175_000,
                request_id=f"{PREFIX}order",
                submitted_at=paid_at,
            )
            db.add(order)
            db.flush()
            item = CommerceOrderItem(
                order_id=order.id,
                product_id=product.id,
                plan_id=plan.id,
                offer_id=offer.id,
                product_slug=product.slug,
                plan_slug=plan.slug,
                offer_slug=offer.slug,
                product_name=product.name,
                plan_name=plan.name,
                offer_name=offer.name,
                offer_type=ProductOfferType.RENTAL.value,
                duration_days=30,
                quantity=1,
                unit_amount=175_000,
                line_total=175_000,
            )
            payment = CommercePayment(
                payment_reference=f"{PREFIX}pay",
                order_id=order.id,
                request_id=f"{PREFIX}pay",
                provider_code="DOKU_CHECKOUT_SANDBOX",
                provider_payment_id=f"{PREFIX}pay",
                amount=175_000,
                currency="IDR",
                status=CommercePaymentStatus.PAID,
                paid_at=paid_at,
            )
            db.add_all([item, payment])
            db.flush()
            purchase = CommercePurchase(
                purchase_reference=f"{PREFIX}pur",
                customer_id=customer.id,
                order_id=order.id,
                order_item_id=item.id,
                payment_id=payment.id,
                product_id=product.id,
                plan_id=plan.id,
                offer_id=offer.id,
                status=CommercePurchaseStatus.PAID,
                purchased_at=paid_at,
            )
            db.add(purchase)
            db.flush()
            expires_at = paid_at + timedelta(days=30)
            ref_suffix = f"{os.getpid() % 100000:05d}{(len(str(os.getpid())))}"
            # RentalEntitlement.entitlement_reference is String(32); keep short.
            entitlement = RentalEntitlement(
                entitlement_reference=f"RNT-PGBI{ref_suffix}"[:32],
                purchase_id=purchase.id,
                customer_id=customer.id,
                order_id=order.id,
                product_id=product.id,
                plan_id=plan.id,
                offer_id=offer.id,
                duration_days=30,
                starts_at=paid_at,
                expires_at=expires_at,
                status=RentalEntitlementStatus.ACTIVE,
            )
            db.add(entitlement)
            db.flush()

            def_product = Product(
                slug=f"{PREFIX}bot", name="pgbi bot", description=None
            )
            db.add(def_product)
            db.flush()
            definition = BotDefinition(
                key=f"{PREFIX}def", product_id=def_product.id
            )
            db.add(definition)
            db.flush()
            release = BotDefinitionRelease(
                definition_id=definition.id,
                version="1.0.0",
                runtime_metadata={},
                is_current=True,
                is_active=True,
            )
            db.add(release)
            db.flush()
            db.commit()

            entitlement_id = entitlement.id
            definition_id = definition.id
            release_id = release.id
            instance_key = f"{PREFIX}inst"

        barrier = threading.Barrier(2)
        outcomes: dict[str, str] = {}

        def _attempt(tag: str) -> None:
            with Session(engine) as db:
                owner = db.merge(OWNER)
                barrier.wait(timeout=30)
                try:
                    instance = link_service.ensure_instance_for_rental_entitlement(
                        db,
                        owner=owner,
                        rental_entitlement_id=entitlement_id,
                        definition_id=definition_id,
                        release_id=release_id,
                        instance_key=instance_key,
                    )
                    # Losing session must stay usable: read back through it.
                    reread = link_service.get_instance_for_rental_entitlement(
                        db, entitlement_id
                    )
                    assert reread is not None and reread.id == instance.id
                    assert reread.ownership == BotInstanceOwnership.CUSTOMER
                    outcomes[tag] = f"ok:{instance.id}"
                except Exception as exc:  # fail loudly, never silent
                    outcomes[tag] = f"error:{type(exc).__name__}:{exc}"

        first = threading.Thread(target=_attempt, args=("a",))
        second = threading.Thread(target=_attempt, args=("b",))
        first.start()
        second.start()
        first.join(timeout=60)
        second.join(timeout=60)

        values = list(outcomes.values())
        assert all(value.startswith("ok:") for value in values), values
        assert values[0] == values[1], values

        canonical_id = int(values[0].split(":", 1)[1])
        with Session(engine) as db:
            rows = (
                db.query(BotInstance)
                .filter(BotInstance.rental_entitlement_id == entitlement_id)
                .all()
            )
            assert len(rows) == 1
            assert rows[0].id == canonical_id
            assert rows[0].instance_key == instance_key
            audits = (
                db.query(AuditLog)
                .filter(
                    AuditLog.resource_type == "bot_instance",
                    AuditLog.resource_id == str(canonical_id),
                    AuditLog.action == "rental.bot_instance.link_entitlement",
                )
                .all()
            )
            assert len(audits) == 1
        outcome_holder["canonical_id"] = canonical_id
    finally:
        try:
            with Session(engine) as db:
                canonical_id = outcome_holder.get("canonical_id")
                if canonical_id is not None:
                    for audit in (
                        db.query(AuditLog)
                        .filter(
                            AuditLog.resource_type == "bot_instance",
                            AuditLog.resource_id == str(canonical_id),
                            AuditLog.action
                            == "rental.bot_instance.link_entitlement",
                        )
                        .all()
                    ):
                        db.delete(audit)
                    db.flush()
                for instance in (
                    db.query(BotInstance)
                    .filter(BotInstance.instance_key.like(f"{PREFIX}%"))
                    .all()
                ):
                    db.delete(instance)
                db.flush()
                for entitlement in (
                    db.query(RentalEntitlement)
                    .filter(
                        RentalEntitlement.entitlement_reference.like("%PGBI%")
                    )
                    .all()
                ):
                    db.delete(entitlement)
                for purchase in (
                    db.query(CommercePurchase)
                    .filter(CommercePurchase.purchase_reference.like(f"{PREFIX}%"))
                    .all()
                ):
                    db.delete(purchase)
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
                for release in (
                    db.query(BotDefinitionRelease)
                    .join(
                        BotDefinition,
                        BotDefinition.id == BotDefinitionRelease.definition_id,
                    )
                    .filter(BotDefinition.key.like(f"{PREFIX}%"))
                    .all()
                ):
                    db.delete(release)
                for definition in (
                    db.query(BotDefinition)
                    .filter(BotDefinition.key.like(f"{PREFIX}%"))
                    .all()
                ):
                    db.delete(definition)
                for offer in (
                    db.query(ProductOffer)
                    .filter(ProductOffer.slug.like(f"{PREFIX}%"))
                    .all()
                ):
                    db.delete(offer)
                for plan in (
                    db.query(ProductPlan)
                    .filter(ProductPlan.slug.like(f"{PREFIX}%"))
                    .all()
                ):
                    db.delete(plan)
                for product in (
                    db.query(Product)
                    .filter(Product.slug.like(f"{PREFIX}%"))
                    .all()
                ):
                    db.delete(product)
                for customer in (
                    db.query(Customer)
                    .filter(Customer.telegram_user_id == CUSTOMER_TELEGRAM_ID)
                    .all()
                ):
                    db.delete(customer)
                db.commit()
        finally:
            engine.dispose()
