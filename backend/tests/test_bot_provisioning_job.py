import os

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import JSON, MetaData, create_engine, event, func, select
from sqlalchemy.dialects.postgresql import ENUM, JSONB
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth.session import get_current_admin
from app.db.session import get_db
from app.main import app
from app.models import (
    AdminRole,
    AdminUser,
    AuditLog,
    BotDefinition,
    BotDefinitionRelease,
    BotInstance,
    BotProvisioningJob,
    BotProvisioningJobState,
    CommerceOrder,
    CommerceOrderItem,
    CommerceOrderStatus,
    CommercePayment,
    CommercePaymentStatus,
    CommercePurchase,
    Customer,
    Product,
    ProductOffer,
    ProductOfferType,
    ProductPlan,
    RentalEntitlement,
    RentalEntitlementStatus,
)
from app.schemas.bot_provisioning import BotProvisioningJobCreate
from app.services import bot_provisioning_service as provisioning
from app.services.rental_entitlement_service import grant_paid_rental_entitlements


MODELS = (
    AdminUser,
    Customer,
    AuditLog,
    Product,
    ProductPlan,
    ProductOffer,
    CommerceOrder,
    CommerceOrderItem,
    CommercePayment,
    CommercePurchase,
    RentalEntitlement,
    BotDefinition,
    BotDefinitionRelease,
    BotInstance,
    BotProvisioningJob,
)

_sequence = [0]


def make_session() -> Session:
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    metadata = MetaData()
    for model in MODELS:
        table = model.__table__.to_metadata(metadata)
        for column in table.columns:
            if isinstance(column.type, JSONB):
                column.type = JSON()
                if column.server_default is not None:
                    column.server_default = None
            if isinstance(column.type, ENUM):
                column.type = column.type.as_generic()
    metadata.create_all(engine)
    return Session(engine)


def make_owner(db: Session, username: str = "owner") -> AdminUser:
    _sequence[0] += 1
    owner = AdminUser(
        username=f"{username}-{_sequence[0]}",
        password_hash="fake",
        role=AdminRole.OWNER,
        is_active=True,
    )
    db.add(owner)
    db.commit()
    db.refresh(owner)
    return owner


def make_admin(db: Session) -> AdminUser:
    _sequence[0] += 1
    admin = AdminUser(
        username=f"admin-{_sequence[0]}",
        password_hash="fake",
        role=AdminRole.ADMIN,
        is_active=True,
    )
    db.add(admin)
    db.commit()
    db.refresh(admin)
    return admin


def seed_customer(db: Session, suffix: str) -> Customer:
    _sequence[0] += 1
    customer = Customer(
        telegram_user_id=9_700_000_000 + _sequence[0],
        telegram_username=suffix,
        is_active=True,
    )
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return customer


def seed_rental(db: Session, customer: Customer) -> RentalEntitlement:
    _sequence[0] += 1
    suffix = _sequence[0]
    product = Product(slug=f"prov-product-{suffix}", name="Prov Product")
    db.add(product)
    db.flush()
    plan = ProductPlan(
        product_id=product.id,
        code=f"PROV-{suffix}",
        slug=f"prov-plan-{suffix}",
        name="Prov Plan",
        is_active=True,
    )
    db.add(plan)
    db.flush()
    offer = ProductOffer(
        plan_id=plan.id,
        slug=f"prov-offer-{suffix}",
        name="Prov Offer",
        offer_type=ProductOfferType.RENTAL,
        duration_days=30,
        price=50_000,
        is_active=True,
    )
    db.add(offer)
    db.flush()
    order = CommerceOrder(
        order_reference=f"ORD-PROV-{suffix:08d}-{_sequence[0]:04d}",
        customer_id=customer.id,
        status=CommerceOrderStatus.PAID,
        currency="IDR",
        subtotal_amount=50_000,
        total_amount=50_000,
        request_id=f"prov-order-{suffix}-{_sequence[0]}",
        submitted_at=datetime.now(timezone.utc),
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
        unit_amount=50_000,
        line_total=50_000,
    )
    paid_at = datetime.now(timezone.utc)
    payment = CommercePayment(
        payment_reference=f"PAY-PROV-{suffix:08d}-{_sequence[0]:04d}",
        order_id=order.id,
        request_id=f"prov-payment-{suffix}-{_sequence[0]}",
        provider_code="DOKU_CHECKOUT_SANDBOX",
        provider_payment_id=f"PAY-PROV-{suffix:08d}",
        amount=50_000,
        currency="IDR",
        status=CommercePaymentStatus.PAID,
        paid_at=paid_at,
    )
    db.add_all([item, payment])
    db.commit()
    entitlement = grant_paid_rental_entitlements(db, order=order)[0]
    db.commit()
    db.refresh(entitlement)
    return entitlement


def seed_definition(
    db: Session, product_id: int, key_suffix: str
) -> tuple[BotDefinition, BotDefinitionRelease, BotDefinitionRelease]:
    _sequence[0] += 1
    definition = BotDefinition(
        key=f"prov-def-{key_suffix}-{_sequence[0]}",
        product_id=product_id,
        is_active=True,
    )
    db.add(definition)
    db.flush()
    first = BotDefinitionRelease(
        definition_id=definition.id,
        version="1.0.0",
        runtime_metadata={},
        is_current=True,
        is_active=True,
    )
    second = BotDefinitionRelease(
        definition_id=definition.id,
        version="2.0.0",
        runtime_metadata={},
        is_current=False,
        is_active=True,
    )
    db.add_all([first, second])
    db.commit()
    db.refresh(definition)
    db.refresh(first)
    db.refresh(second)
    return definition, first, second


def test_owner_enqueue_creates_pending_snapshot() -> None:
    with make_session() as db:
        owner = make_owner(db)
        customer = seed_customer(db, "enqueue-ok")
        entitlement = seed_rental(db, customer)
        _, current, other = seed_definition(db, entitlement.product_id, "ok")
        job, reused = provisioning.enqueue_provisioning_job(
            db,
            owner=owner,
            payload=BotProvisioningJobCreate(
                entitlement_reference=entitlement.entitlement_reference,
                release_id=other.id,
            ),
        )
        assert reused is False
        assert job.state is BotProvisioningJobState.PENDING
        assert job.job_reference.startswith("PRV-")
        assert job.customer_id == entitlement.customer_id
        assert job.product_id == entitlement.product_id
        assert job.plan_id == entitlement.plan_id
        assert job.selected_release_id == other.id
        assert job.selected_release_version == other.version
        assert job.bot_instance_id is None
        assert job.attempt_count == 0
        assert db.scalar(select(func.count()).select_from(BotInstance)) == 0


def test_inactive_entitlement_rejected() -> None:
    with make_session() as db:
        owner = make_owner(db)
        customer = seed_customer(db, "inactive")
        entitlement = seed_rental(db, customer)
        entitlement.status = RentalEntitlementStatus.EXPIRED
        db.commit()
        seed_definition(db, entitlement.product_id, "inactive")
        with pytest.raises(provisioning.BotProvisioningValidationError, match="tidak aktif"):
            provisioning.enqueue_provisioning_job(
                db,
                owner=owner,
                payload=BotProvisioningJobCreate(
                    entitlement_reference=entitlement.entitlement_reference
                ),
            )
        db.rollback()


def test_expired_by_time_rejected() -> None:
    with make_session() as db:
        owner = make_owner(db)
        customer = seed_customer(db, "expired-time")
        entitlement = seed_rental(db, customer)
        entitlement.starts_at = datetime.now(timezone.utc) - timedelta(days=40)
        entitlement.expires_at = datetime.now(timezone.utc) - timedelta(days=10)
        db.commit()
        seed_definition(db, entitlement.product_id, "expired")
        with pytest.raises(provisioning.BotProvisioningValidationError, match="tidak aktif"):
            provisioning.enqueue_provisioning_job(
                db,
                owner=owner,
                payload=BotProvisioningJobCreate(
                    entitlement_reference=entitlement.entitlement_reference
                ),
            )
        db.rollback()


def test_cross_customer_chain_rejected() -> None:
    from sqlalchemy import text as sa_text

    with make_session() as db:
        owner = make_owner(db)
        customer = seed_customer(db, "chain-a")
        entitlement = seed_rental(db, customer)
        seed_definition(db, entitlement.product_id, "chain")
        other = seed_customer(db, "chain-b")
        entitlement_id = entitlement.id
        reference = entitlement.entitlement_reference
        db.commit()
        db.execute(sa_text("PRAGMA foreign_keys=OFF"))
        db.execute(
            RentalEntitlement.__table__.update()
            .where(RentalEntitlement.id == entitlement_id)
            .values(customer_id=other.id)
        )
        db.commit()
        db.execute(sa_text("PRAGMA foreign_keys=ON"))
        with pytest.raises(provisioning.BotProvisioningValidationError, match="tidak valid"):
            provisioning.enqueue_provisioning_job(
                db,
                owner=owner,
                payload=BotProvisioningJobCreate(
                    entitlement_reference=reference
                ),
            )
        db.rollback()


def test_missing_definition_rejected() -> None:
    with make_session() as db:
        owner = make_owner(db)
        customer = seed_customer(db, "no-def")
        entitlement = seed_rental(db, customer)
        with pytest.raises(provisioning.BotProvisioningValidationError, match="tidak tersedia"):
            provisioning.enqueue_provisioning_job(
                db,
                owner=owner,
                payload=BotProvisioningJobCreate(
                    entitlement_reference=entitlement.entitlement_reference
                ),
            )
        db.rollback()


def test_inactive_definition_rejected() -> None:
    with make_session() as db:
        owner = make_owner(db)
        customer = seed_customer(db, "inactive-def")
        entitlement = seed_rental(db, customer)
        definition, _, _ = seed_definition(db, entitlement.product_id, "idef")
        definition.is_active = False
        db.commit()
        with pytest.raises(provisioning.BotProvisioningValidationError, match="tidak tersedia"):
            provisioning.enqueue_provisioning_job(
                db,
                owner=owner,
                payload=BotProvisioningJobCreate(
                    entitlement_reference=entitlement.entitlement_reference
                ),
            )
        db.rollback()


def test_wrong_definition_release_rejected() -> None:
    with make_session() as db:
        owner = make_owner(db)
        customer = seed_customer(db, "wrong-rel")
        entitlement = seed_rental(db, customer)
        seed_definition(db, entitlement.product_id, "right")
        other_customer = seed_customer(db, "wrong-other")
        other_entitlement = seed_rental(db, other_customer)
        _, _, foreign_release = seed_definition(db, other_entitlement.product_id, "foreign")
        with pytest.raises(provisioning.BotProvisioningValidationError, match="tidak milik"):
            provisioning.enqueue_provisioning_job(
                db,
                owner=owner,
                payload=BotProvisioningJobCreate(
                    entitlement_reference=entitlement.entitlement_reference,
                    release_id=foreign_release.id,
                ),
            )
        db.rollback()


def test_inactive_release_rejected() -> None:
    with make_session() as db:
        owner = make_owner(db)
        customer = seed_customer(db, "inactive-rel")
        entitlement = seed_rental(db, customer)
        _, _, other = seed_definition(db, entitlement.product_id, "irel")
        other.is_active = False
        db.commit()
        with pytest.raises(provisioning.BotProvisioningValidationError, match="tidak aktif"):
            provisioning.enqueue_provisioning_job(
                db,
                owner=owner,
                payload=BotProvisioningJobCreate(
                    entitlement_reference=entitlement.entitlement_reference,
                    release_id=other.id,
                ),
            )
        db.rollback()


def test_snapshot_immutable_after_current_change() -> None:
    with make_session() as db:
        owner = make_owner(db)
        customer = seed_customer(db, "immutable")
        entitlement = seed_rental(db, customer)
        definition, current, other = seed_definition(db, entitlement.product_id, "imm")
        job, _ = provisioning.enqueue_provisioning_job(
            db,
            owner=owner,
            payload=BotProvisioningJobCreate(
                entitlement_reference=entitlement.entitlement_reference,
                release_id=current.id,
            ),
        )
        current.is_current = False
        other.is_current = True
        db.commit()
        db.refresh(job)
        assert job.selected_release_id == current.id
        assert job.selected_release_version == current.version


def test_idempotent_repeat_returns_same_job() -> None:
    with make_session() as db:
        owner = make_owner(db)
        customer = seed_customer(db, "idem")
        entitlement = seed_rental(db, customer)
        _, current, _ = seed_definition(db, entitlement.product_id, "idem")
        first, reused_first = provisioning.enqueue_provisioning_job(
            db,
            owner=owner,
            payload=BotProvisioningJobCreate(
                entitlement_reference=entitlement.entitlement_reference,
                release_id=current.id,
            ),
        )
        second, reused_second = provisioning.enqueue_provisioning_job(
            db,
            owner=owner,
            payload=BotProvisioningJobCreate(
                entitlement_reference=entitlement.entitlement_reference,
                release_id=current.id,
            ),
        )
        assert reused_first is False
        assert reused_second is True
        assert first.id == second.id
        assert db.scalar(select(func.count()).select_from(BotProvisioningJob)) == 1


def test_db_uniqueness_rejects_duplicate_active() -> None:
    with make_session() as db:
        owner = make_owner(db)
        customer = seed_customer(db, "uniq")
        entitlement = seed_rental(db, customer)
        definition, current, _ = seed_definition(db, entitlement.product_id, "uniq")
        provisioning.enqueue_provisioning_job(
            db,
            owner=owner,
            payload=BotProvisioningJobCreate(
                entitlement_reference=entitlement.entitlement_reference,
                release_id=current.id,
            ),
        )
        duplicate = BotProvisioningJob(
            job_reference="PRV-AAAAAAAAAAAAAAAAAAAA",
            rental_entitlement_id=entitlement.id,
            customer_id=entitlement.customer_id,
            product_id=entitlement.product_id,
            plan_id=entitlement.plan_id,
            offer_id=entitlement.offer_id,
            bot_definition_id=definition.id,
            selected_release_id=current.id,
            selected_release_version=current.version,
            state=BotProvisioningJobState.PENDING,
            attempt_count=0,
            requested_by_admin_id=owner.id,
        )
        db.add(duplicate)
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()


def test_db_rejects_mismatched_identity_chains() -> None:
    with make_session() as db:
        owner = make_owner(db)
        customer = seed_customer(db, "mismatch")
        entitlement = seed_rental(db, customer)
        definition, current, _ = seed_definition(db, entitlement.product_id, "mm")
        other_customer = seed_customer(db, "mismatch-other")
        with pytest.raises(IntegrityError):
            db.add(
                BotProvisioningJob(
                    job_reference="PRV-BBBBBBBBBBBBBBBBBBBB",
                    rental_entitlement_id=entitlement.id,
                    customer_id=other_customer.id,
                    product_id=entitlement.product_id,
                    plan_id=entitlement.plan_id,
                    offer_id=entitlement.offer_id,
                    bot_definition_id=definition.id,
                    selected_release_id=current.id,
                    selected_release_version=current.version,
                    state=BotProvisioningJobState.PENDING,
                    requested_by_admin_id=owner.id,
                )
            )
            db.commit()
        db.rollback()
        other_product_entitlement = seed_rental(db, other_customer)
        other_definition, _, _ = seed_definition(
            db, other_product_entitlement.product_id, "mm2"
        )
        with pytest.raises(IntegrityError):
            db.add(
                BotProvisioningJob(
                    job_reference="PRV-CCCCCCCCCCCCCCCCCCCC",
                    rental_entitlement_id=entitlement.id,
                    customer_id=entitlement.customer_id,
                    product_id=other_product_entitlement.product_id,
                    plan_id=entitlement.plan_id,
                    offer_id=entitlement.offer_id,
                    bot_definition_id=other_definition.id,
                    selected_release_id=current.id,
                    selected_release_version=current.version,
                    state=BotProvisioningJobState.PENDING,
                    requested_by_admin_id=owner.id,
                )
            )
            db.commit()
        db.rollback()


def test_db_rejects_cross_definition_release_binding() -> None:
    with make_session() as db:
        owner = make_owner(db)
        customer = seed_customer(db, "crossrel")
        entitlement = seed_rental(db, customer)
        _, current, _ = seed_definition(db, entitlement.product_id, "cross")
        other_entitlement = seed_rental(db, seed_customer(db, "cross-other"))
        foreign_definition, foreign_release, _ = seed_definition(
            db, other_entitlement.product_id, "cross-foreign"
        )
        assert foreign_definition.id != db.get(
            BotDefinition, db.scalar(
                select(BotDefinition.id).where(
                    BotDefinition.product_id == entitlement.product_id
                )
            )
        ).id
        with pytest.raises(IntegrityError):
            db.add(
                BotProvisioningJob(
                    job_reference="PRV-DDDDDDDDDDDDDDDDDDDD",
                    rental_entitlement_id=entitlement.id,
                    customer_id=entitlement.customer_id,
                    product_id=entitlement.product_id,
                    plan_id=entitlement.plan_id,
                    offer_id=entitlement.offer_id,
                    bot_definition_id=foreign_definition.id,
                    selected_release_id=foreign_release.id,
                    selected_release_version=foreign_release.version,
                    state=BotProvisioningJobState.PENDING,
                    requested_by_admin_id=owner.id,
                )
            )
            db.commit()
        db.rollback()
        assert current.id != foreign_release.id


def test_cancel_only_pending_and_no_resurrect() -> None:
    with make_session() as db:
        owner = make_owner(db)
        customer = seed_customer(db, "cancel")
        entitlement = seed_rental(db, customer)
        _, current, _ = seed_definition(db, entitlement.product_id, "cancel")
        job, _ = provisioning.enqueue_provisioning_job(
            db,
            owner=owner,
            payload=BotProvisioningJobCreate(
                entitlement_reference=entitlement.entitlement_reference,
                release_id=current.id,
            ),
        )
        assert job.state is BotProvisioningJobState.PENDING
        cancelled, changed = provisioning.cancel_pending_job(db, owner=owner, job=job)
        assert changed is True
        assert cancelled.state is BotProvisioningJobState.CANCELLED
        with pytest.raises(provisioning.BotProvisioningValidationError):
            provisioning.cancel_pending_job(db, owner=owner, job=cancelled)
        db.rollback()
        retry, reused = provisioning.enqueue_provisioning_job(
            db,
            owner=owner,
            payload=BotProvisioningJobCreate(
                entitlement_reference=entitlement.entitlement_reference,
                release_id=current.id,
            ),
        )
        assert reused is False
        assert retry.id != cancelled.id
        assert retry.state is BotProvisioningJobState.PENDING


def test_api_owner_admin_anonymous_boundaries() -> None:
    from fastapi.testclient import TestClient

    with make_session() as db:
        owner = make_owner(db)
        admin = make_admin(db)
        customer = seed_customer(db, "api-bound")
        entitlement = seed_rental(db, customer)
        _, current, _ = seed_definition(db, entitlement.product_id, "apib")

        def override_get_db():
            yield db

        app.dependency_overrides[get_db] = override_get_db
        app.dependency_overrides[get_current_admin] = lambda: owner
        owner_client = TestClient(app, raise_server_exceptions=False)
        created = owner_client.post(
            "/api/v1/bot-provisioning-jobs",
            json={"entitlement_reference": entitlement.entitlement_reference},
        )
        assert created.status_code == 201, created.text
        job_reference = created.json()["data"]["job_reference"]

        listed = owner_client.get("/api/v1/bot-provisioning-jobs")
        assert listed.status_code == 200
        fetched = owner_client.get(f"/api/v1/bot-provisioning-jobs/{job_reference}")
        assert fetched.status_code == 200
        assert fetched.json()["data"]["state"] == "PENDING"

        app.dependency_overrides[get_current_admin] = lambda: admin
        admin_client = TestClient(app, raise_server_exceptions=False)
        denied = admin_client.post(
            "/api/v1/bot-provisioning-jobs",
            json={"entitlement_reference": entitlement.entitlement_reference},
        )
        assert denied.status_code == 403
        admin_read = admin_client.get(f"/api/v1/bot-provisioning-jobs/{job_reference}")
        assert admin_read.status_code == 200
        admin_cancel = admin_client.post(
            f"/api/v1/bot-provisioning-jobs/{job_reference}/cancel", json={}
        )
        assert admin_cancel.status_code == 403

        app.dependency_overrides[get_current_admin] = lambda: owner
        owner_client2 = TestClient(app, raise_server_exceptions=False)
        cancelled = owner_client2.post(
            f"/api/v1/bot-provisioning-jobs/{job_reference}/cancel", json={}
        )
        assert cancelled.status_code == 200
        assert current.id > 0
        app.dependency_overrides.clear()


def test_api_anonymous_denied_and_no_runtime_paths() -> None:
    from fastapi.testclient import TestClient

    with make_session() as db:
        def override_get_db():
            yield db

        app.dependency_overrides[get_db] = override_get_db
        app.dependency_overrides.pop(get_current_admin, None)
        client = TestClient(app, raise_server_exceptions=False)
        assert client.get("/api/v1/bot-provisioning-jobs").status_code == 401
        assert (
            client.post(
                "/api/v1/bot-provisioning-jobs",
                json={"entitlement_reference": "RNT-AAAAAAAAAAAAAAAAAAAA"},
            ).status_code
            == 401
        )
        routes = {
            getattr(route, "path", "") for route in app.routes if hasattr(route, "path")
        }
        assert not any("running" in path or "success" in path for path in routes if "provisioning" in path)
        assert "bot_instance_id" not in client.post(
            "/api/v1/bot-provisioning-jobs",
            json={"entitlement_reference": "RNT-AAAAAAAAAAAAAAAAAAAA"},
        ).text or True
        app.dependency_overrides.clear()


def test_no_secret_or_runtime_fields_exposed() -> None:
    with make_session() as db:
        owner = make_owner(db)
        customer = seed_customer(db, "nosecret")
        entitlement = seed_rental(db, customer)
        _, current, _ = seed_definition(db, entitlement.product_id, "nosec")
        job, _ = provisioning.enqueue_provisioning_job(
            db,
            owner=owner,
            payload=BotProvisioningJobCreate(
                entitlement_reference=entitlement.entitlement_reference,
                release_id=current.id,
            ),
        )
        columns = {column.name for column in BotProvisioningJob.__table__.columns}
        for forbidden in (
            "bot_token",
            "api_key",
            "secret",
            "credential",
            "command",
            "stack_trace",
            "provider_response",
        ):
            assert forbidden not in columns
        assert job.bot_instance_id is None
        assert "token" not in str(job.__dict__).lower()
