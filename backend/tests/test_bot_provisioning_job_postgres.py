"""Opt-in PostgreSQL constraint proof for RENT-004A (NOT executed by default)."""

import os
import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

import pytest

if os.getenv("BOT_PROVISIONING_POSTGRES_TEST") != "1":
    pytest.skip(
        "Bot provisioning PostgreSQL test requires explicit opt-in.",
        allow_module_level=True,
    )
if os.getenv("APP_ENV") != "test":
    raise RuntimeError("APP_ENV harus persis 'test'.")

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.exc import IntegrityError  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.models import (  # noqa: E402
    AdminRole,
    AdminUser,
    Base,
    BotDefinition,
    BotDefinitionRelease,
    BotProvisioningJob,
    BotProvisioningJobState,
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


DATABASE_URL = os.getenv("DATABASE_URL", "")
parts = urlsplit(DATABASE_URL.replace("postgresql+psycopg", "http", 1))
database_name = parts.path.lstrip("/").lower()
if not DATABASE_URL.startswith("postgresql+psycopg"):
    raise RuntimeError("DATABASE_URL harus memakai postgresql+psycopg.")
if parts.hostname not in {"127.0.0.1", "localhost", "::1"}:
    raise RuntimeError("PostgreSQL provisioning test hanya boleh loopback.")
if not database_name.endswith("_test"):
    raise RuntimeError("Database provisioning harus bernama *_test.")
if any(fragment in database_name for fragment in ("prod", "live", "staging")):
    raise RuntimeError("Database provisioning terlihat non-disposable.")


def _seed_active_job(engine) -> BotProvisioningJob:
    """Create one canonical disposable chain plus a PENDING job."""
    suffix = uuid.uuid4().hex[:10]
    prefix = f"PRV-{suffix}"
    with Session(engine) as db:
        owner = db.merge(
            AdminUser(
                username=f"prv-owner-{suffix}",
                password_hash="fake",
                role=AdminRole.OWNER,
                is_active=True,
            )
        )
        db.flush()
        customer = Customer(
            telegram_user_id=78_000_000_000 + (int(suffix, 16) % 900_000_000),
            telegram_username=f"{prefix}-cust",
            is_active=True,
        )
        db.add(customer)
        db.flush()
        product = Product(slug=f"{prefix}-rental", name="prv rental", description=None)
        db.add(product)
        db.flush()
        plan = ProductPlan(
            product_id=product.id,
            code="RENT",
            slug=f"{prefix}-plan",
            name="Rental Plan",
            is_active=True,
        )
        db.add(plan)
        db.flush()
        offer = ProductOffer(
            plan_id=plan.id,
            slug=f"{prefix}-offer",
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
            order_reference=f"{prefix}-order",
            customer_id=customer.id,
            status=CommerceOrderStatus.PAID,
            currency="IDR",
            subtotal_amount=175_000,
            total_amount=175_000,
            request_id=f"{prefix}-order",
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
            payment_reference=f"{prefix}-pay",
            order_id=order.id,
            request_id=f"{prefix}-pay",
            provider_code="DOKU_CHECKOUT_SANDBOX",
            provider_payment_id=f"{prefix}-pay",
            amount=175_000,
            currency="IDR",
            status=CommercePaymentStatus.PAID,
            paid_at=paid_at,
        )
        db.add_all([item, payment])
        db.flush()
        purchase = CommercePurchase(
            purchase_reference=f"{prefix}-pur",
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
        entitlement = RentalEntitlement(
            entitlement_reference=f"RNT-{suffix}",
            purchase_id=purchase.id,
            customer_id=customer.id,
            order_id=order.id,
            product_id=product.id,
            plan_id=plan.id,
            offer_id=offer.id,
            duration_days=30,
            starts_at=paid_at,
            expires_at=paid_at + timedelta(days=30),
            status=RentalEntitlementStatus.ACTIVE,
        )
        db.add(entitlement)
        db.flush()
        definition = BotDefinition(
            key=f"{prefix}-def", product_id=product.id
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
        job = BotProvisioningJob(
            job_reference=f"PRV-{suffix}-job",
            rental_entitlement_id=entitlement.id,
            customer_id=customer.id,
            product_id=product.id,
            plan_id=plan.id,
            offer_id=offer.id,
            bot_definition_id=definition.id,
            selected_release_id=release.id,
            selected_release_version=release.version,
            state=BotProvisioningJobState.PENDING,
            requested_by_admin_id=owner.id,
        )
        db.add(job)
        db.commit()
        db.refresh(job)
        db.expunge(job)
        return job


def test_postgres_rejects_duplicate_active_provisioning_job() -> None:
    engine = create_engine(DATABASE_URL)
    try:
        Base.metadata.create_all(engine, checkfirst=True)
        seeded = _seed_active_job(engine)
        with Session(engine) as db:
            existing = db.get(BotProvisioningJob, seeded.id)
            assert existing is not None, "Butuh satu job aktif disposable untuk proof."
            duplicate = BotProvisioningJob(
                job_reference="PRV-FFFFFFFFFFFFFFFFFFFF",
                rental_entitlement_id=existing.rental_entitlement_id,
                customer_id=existing.customer_id,
                product_id=existing.product_id,
                plan_id=existing.plan_id,
                offer_id=existing.offer_id,
                bot_definition_id=existing.bot_definition_id,
                selected_release_id=existing.selected_release_id,
                selected_release_version=existing.selected_release_version,
                state=BotProvisioningJobState.PENDING,
                requested_by_admin_id=existing.requested_by_admin_id,
            )
            db.add(duplicate)
            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()
    finally:
        engine.dispose()


def test_postgres_rejects_mismatched_provisioning_chains() -> None:
    engine = create_engine(DATABASE_URL)
    try:
        Base.metadata.create_all(engine, checkfirst=True)
        seeded = _seed_active_job(engine)
        with Session(engine) as db:
            existing = db.get(BotProvisioningJob, seeded.id)
            assert existing is not None, "Butuh satu job disposable untuk proof."
            mismatched = BotProvisioningJob(
                job_reference="PRV-EEEEEEEEEEEEEEEEEEEE",
                rental_entitlement_id=existing.rental_entitlement_id,
                customer_id=existing.customer_id + 999_999,
                product_id=existing.product_id,
                plan_id=existing.plan_id,
                offer_id=existing.offer_id,
                bot_definition_id=existing.bot_definition_id,
                selected_release_id=existing.selected_release_id,
                selected_release_version=existing.selected_release_version,
                state=BotProvisioningJobState.FAILED,
                requested_by_admin_id=existing.requested_by_admin_id,
            )
            db.add(mismatched)
            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()
    finally:
        engine.dispose()
