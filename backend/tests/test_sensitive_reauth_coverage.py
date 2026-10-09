"""WEB-AUTH-09 covered-mutation fresh OWNER re-auth contract (AUTH-010).

Every listed endpoint is a high-risk Web control-plane mutation. The contract is
deliberately narrow and fail-closed:

* an authenticated session alone never reaches the mutation;
* the request body must carry a fresh OWNER password;
* the proof is verified before any target lookup, so a missing or wrong proof
  cannot be used to discover whether the target exists;
* the response is generic, and the submitted password is never persisted,
  logged, or audited;
* the existing ``reauth:*`` DB-backed throttle still applies.

The suite uses only synthetic identities, an in-memory SQLite schema, and no
live provider or Telegram action.
"""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import (
    BigInteger,
    Integer,
    JSON,
    MetaData,
    create_engine,
    event,
    select,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth.password import hash_password
from app.auth.session import get_current_admin
from app.db.session import get_db
from app.main import app
from app.models import (
    AdminLoginAttempt,
    AdminRole,
    AdminUser,
    AuditLog,
    BotRegistry,
)


OWNER_PASSWORD = "SyntheticOwnerReauth12345!"
WRONG_PASSWORD = "SyntheticWrongPassword12345!"
OWNER_PASSWORD_HASH = hash_password(OWNER_PASSWORD)
OWNER_ID = 990
ADMIN_ID = 991


@compiles(JSONB, "sqlite")
def _compile_jsonb_sqlite(type_, compiler, **kw):
    return "JSON"


@pytest.fixture()
def covered_env():
    from app.models.base import Base

    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=OFF")
        cursor.close()

    # Copy every mapped table definition instead of using Base.metadata directly so
    # the production models keep their PostgreSQL defaults and column types.
    metadata = MetaData()
    for table in Base.metadata.sorted_tables:
        copied = table.to_metadata(metadata)
        for column in copied.columns:
            if isinstance(column.type, JSONB):
                # SQLite cannot parse the PostgreSQL `'{}'::jsonb` cast default.
                column.type = JSON()
                if column.server_default is not None:
                    column.server_default = None
            if column.primary_key and isinstance(column.type, BigInteger):
                column.type = Integer()
    metadata.create_all(engine)

    db = Session(engine, expire_on_commit=False)
    owner = AdminUser(
        id=OWNER_ID,
        username="reauth-coverage-owner",
        password_hash=OWNER_PASSWORD_HASH,
        role=AdminRole.OWNER,
        is_active=True,
    )
    admin = AdminUser(
        id=ADMIN_ID,
        username="reauth-coverage-admin",
        password_hash=hash_password("SyntheticAdminPass12345!"),
        role=AdminRole.ADMIN,
        is_active=True,
    )
    db.add_all([owner, admin])
    db.commit()

    previous_overrides = app.dependency_overrides.copy()
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_admin] = lambda: owner
    client = TestClient(app, raise_server_exceptions=False)

    def cleanup():
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous_overrides)
        db.close()
        engine.dispose()

    try:
        yield client, db, owner, admin
    finally:
        cleanup()


# Each case targets a covered endpoint. Target identifiers intentionally point at
# rows that do not exist: the guard must answer before any target lookup happens,
# so the response must be identical for existing and missing targets.
COVERED_MUTATIONS = (
    ("PUT", "/api/v1/commerce/payment-methods", {
        "qris_enabled": True, "dana_enabled": False,
        "confirmation": "UBAH", "reason": "covered re-auth",
    }),
    ("POST", "/api/v1/admins", {"username": "x", "password": "UserPass12345!"}),
    ("POST", "/api/v1/admins/invites", {"username": "x", "email": "x@example.test"}),
    (
        "PATCH",
        "/api/v1/admins/4242",
        {"is_active": False},
    ),
    (
        "PATCH",
        "/api/v1/admins/4242/permissions",
        {"permissions": ["audit.read"]},
    ),
    (
        "POST",
        "/api/v1/payment/broadcast/jobs/4242/dispatch",
        {"reason": "covered re-auth", "confirmation": "SEND"},
    ),
    (
        "POST",
        "/api/v1/payment/broadcast/jobs/4242/cancel",
        {"reason": "covered re-auth", "confirmation": "CANCEL"},
    ),
    (
        "POST",
        "/api/v1/telegram-actions/4242/cancel",
        {"confirmation": "CANCEL", "reason": "covered re-auth"},
    ),
    (
        "POST",
        "/api/v1/telegram-actions/4242/retry",
        {"confirmation": "RETRY", "reason": "covered re-auth"},
    ),
    (
        "POST",
        "/api/v1/telegram-actions/4242/transaction-recovery",
        {
            "confirmation": "RECOVER",
            "resolution": "DELIVERED",
            "reason": "covered re-auth",
            "telegram_message_id": 1,
            "telegram_chat_id": 2,
        },
    ),
    (
        "POST",
        "/api/v1/payment/manual-sales",
        {
            "request_id": "reauth-sale-1",
            "user_id": 1001,
            "package_id": 51,
            "amount": 1000,
        },
    ),
    (
        "POST",
        "/api/v1/payment/manual-claims",
        {"request_id": "reauth-claim-1", "package_id": 51, "amount": 1000},
    ),
    (
        "POST",
        "/api/v1/payment/manual-claims/RCLAIM/redeem",
        {"request_id": "reauth-redeem-1", "user_id": 1001},
    ),
    (
        "POST",
        "/api/v1/payment/memberships/4242/packages/51/revoke",
        {"confirmation": "REVOKE", "reason": "covered re-auth"},
    ),
    (
        "POST",
        "/api/v1/payment/memberships/4242/packages/51/restore",
        {"confirmation": "RESTORE", "reason": "covered re-auth"},
    ),
    (
        "POST",
        "/api/v1/payment/rejoin/4242/approve",
        {"confirmation": "APPROVE"},
    ),
    (
        "POST",
        "/api/v1/payment/rejoin/4242/reject",
        {"confirmation": "REJECT", "reason": "covered re-auth"},
    ),
    (
        "POST",
        "/api/v1/payment/transactions/4242/approve",
        {"confirmation": "APPROVE"},
    ),
    (
        "POST",
        "/api/v1/payment/transactions/4242/reject",
        {"confirmation": "REJECT", "reason": "covered re-auth"},
    ),
    (
        "POST",
        "/api/v1/bot-blocklist/block",
        {"user_id": 4242, "reason": "covered re-auth", "confirmation": "BLOCK"},
    ),
    (
        "POST",
        "/api/v1/bot-blocklist/4242/unblock",
        {"reason": "covered re-auth", "confirmation": "UNBLOCK"},
    ),
    (
        "POST",
        "/api/v1/bots",
        {"bot_key": "covered", "name": "Covered", "bot_type": "payment"},
    ),
    ("PATCH", "/api/v1/bots/4242", {"name": "Covered"}),
    ("POST", "/api/v1/bot-definitions", {"key": "covered", "product_id": 1}),
    ("PATCH", "/api/v1/bot-definitions/4242", {"is_active": False}),
    (
        "POST",
        "/api/v1/bot-definitions/4242/releases",
        {"version": "1.0.0", "is_current": True},
    ),
    (
        "PATCH",
        "/api/v1/bot-definitions/4242/releases/4243",
        {"is_current": False},
    ),
    (
        "POST",
        "/api/v1/bot-instances",
        {"instance_key": "covered", "definition_id": 1, "ownership": "internal"},
    ),
    (
        "POST",
        "/api/v1/bot-instances/rental",
        {
            "rental_entitlement_id": 1,
            "definition_id": 1,
            "instance_key": "covered-rental",
        },
    ),
    (
        "POST",
        "/api/v1/bot-instances/4242/lifecycle",
        {"is_active": False},
    ),
    # === Payment support tickets ===
    (
        "POST",
        "/api/v1/payment/support/4242/reply",
        {"request_id": "reauth-reply-1", "message": "Test reply"},
    ),
    (
        "POST",
        "/api/v1/payment/support/4242/close",
        {"request_id": "reauth-close-1"},
    ),
    (
        "POST",
        "/api/v1/payment/support/4242/reopen",
        {"request_id": "reauth-reopen-1"},
    ),
    # === Payment talents ===
    (
        "POST",
        "/api/v1/payment/talents",
        {"id": 987654321, "nama": "Covered Talent", "vs_enabled": True},
    ),
    (
        "PUT",
        "/api/v1/payment/talents/4242",
        {"nama": "Updated", "vs_enabled": False},
    ),
    (
        "DELETE",
        "/api/v1/payment/talents/4242",
        {"confirmation": "HAPUS"},
    ),
    # === Broadcast templates ===
    (
        "PUT",
        "/api/v1/payment/broadcast/templates/4242",
        {
            "name": "Updated Template",
            "media_type": "text",
            "caption": "Updated",
            "reason": "covered re-auth",
            "confirmation": "BROADCAST",
        },
    ),
    # === Payment channels ===
    (
        "PUT",
        "/api/v1/payment/channels/4242",
        {
            "name": "Updated Channel",
            "purpose": "testimonial",
            "access_type": "public",
            "username": "testchannel",
            "reason": "covered re-auth",
            "confirmation": "CHANNEL",
        },
    ),
    (
        "POST",
        "/api/v1/payment/channels/4242/lifecycle",
        {"retired": True, "reason": "covered re-auth", "confirmation": "CHANNEL"},
    ),
    (
        "DELETE",
        "/api/v1/payment/channels/4242",
        {"reason": "covered re-auth", "confirmation": "HAPUS"},
    ),
    # === Payment packages ===
    (
        "PATCH",
        "/api/v1/payment/packages/4242",
        {"nama": "Updated Package"},
    ),
    (
        "POST",
        "/api/v1/payment/packages/4242/lifecycle",
        {"retired": True, "reason": "covered re-auth", "confirmation": "RETIRE"},
    ),
    (
        "DELETE",
        "/api/v1/payment/packages/4242",
        {"reason": "covered re-auth", "confirmation": "HAPUS"},
    ),
    # === Payment promos ===
    (
        "PUT",
        "/api/v1/payment/promos/TESTCODE",
        {"nama": "Updated Promo", "kuota": 1, "type": "fixed", "harga": 1000},
    ),
    (
        "PATCH",
        "/api/v1/payment/promos/TESTCODE/lifecycle",
        {"is_active": False},
    ),
    # === Payment VS Config ===
    (
        "PUT",
        "/api/v1/payment/vs-config/4242",
        {
            "caption": "Updated",
            "image_file_id": "file_xyz",
            "prices": [],
            "reason": "covered re-auth",
            "confirmation": "VCS",
        },
    ),
    # === Catalog manage (AUTH-010 remainder) ===
    (
        "POST",
        "/api/v1/catalog/manage/products",
        {"slug": "reauth-product", "name": "Reauth Product"},
    ),
    (
        "PATCH",
        "/api/v1/catalog/manage/products/4242",
        {"name": "Reauth Product v2"},
    ),
    (
        "POST",
        "/api/v1/catalog/manage/products/4242/lifecycle",
        {"is_active": False},
    ),
    (
        "POST",
        "/api/v1/catalog/manage/plans",
        {
            "product_id": 4242,
            "code": "REAUTH",
            "slug": "reauth",
            "name": "Reauth Plan",
        },
    ),
    (
        "PATCH",
        "/api/v1/catalog/manage/plans/4242",
        {"name": "Reauth Plan v2"},
    ),
    (
        "POST",
        "/api/v1/catalog/manage/plans/4242/lifecycle",
        {"is_active": False},
    ),
    (
        "POST",
        "/api/v1/catalog/manage/capabilities",
        {"key": "reauth_cap", "name": "Reauth Cap", "category": "general"},
    ),
    (
        "PATCH",
        "/api/v1/catalog/manage/capabilities/4242",
        {"name": "Reauth Cap v2"},
    ),
    (
        "POST",
        "/api/v1/catalog/manage/capabilities/4242/lifecycle",
        {"is_active": False},
    ),
    (
        "POST",
        "/api/v1/catalog/manage/plans/4242/capabilities",
        {"capability_id": 4242},
    ),
    (
        "PATCH",
        "/api/v1/catalog/manage/plans/4242/capabilities/4243",
        {"enabled": False},
    ),
    (
        "POST",
        "/api/v1/catalog/manage/offers",
        {
            "plan_id": 4242,
            "slug": "reauth-offer",
            "name": "Reauth Offer",
            "offer_type": "rental",
            "duration_days": 30,
        },
    ),
    (
        "PATCH",
        "/api/v1/catalog/manage/offers/4242",
        {"name": "Reauth Offer v2"},
    ),
    (
        "POST",
        "/api/v1/catalog/manage/offers/4242/lifecycle",
        {"is_active": False},
    ),
    # === Commerce order transitions (AUTH-010 remainder) ===
    (
        "POST",
        "/api/v1/commerce/orders/4242/submit",
        {},
    ),
    (
        "POST",
        "/api/v1/commerce/orders/4242/cancel",
        {},
    ),
    (
        "POST",
        "/api/v1/commerce/manual-payments/MANUALREF/approve",
        {"reason": "Bukti cocok"},
    ),
    (
        "POST",
        "/api/v1/commerce/manual-payments/MANUALREF/reject",
        {"reason": "Bukti tidak cocok"},
    ),
)


@pytest.mark.parametrize(
    ("method", "path", "payload"),
    COVERED_MUTATIONS,
    ids=[f"{method}-{path}" for method, path, _ in COVERED_MUTATIONS],
)
def test_covered_mutation_requires_owner_password_field(covered_env, method, path, payload):
    client, _, _, _ = covered_env

    response = client.request(method, path, json=payload)

    assert response.status_code == 422, response.text
    assert "owner_password" in response.text


@pytest.mark.parametrize(
    ("method", "path", "payload"),
    COVERED_MUTATIONS,
    ids=[f"{method}-{path}" for method, path, _ in COVERED_MUTATIONS],
)
def test_covered_mutation_fails_closed_on_wrong_password(covered_env, method, path, payload):
    client, db, _, _ = covered_env

    response = client.request(
        method,
        path,
        json={**payload, "owner_password": WRONG_PASSWORD},
    )

    assert response.status_code == 403, response.text
    assert response.json()["detail"] == "Konfirmasi password OWNER gagal."


def test_wrong_password_response_does_not_reveal_target_existence(covered_env):
    client, db, _, _ = covered_env
    existing = BotRegistry(
        bot_key="presence-probe",
        name="Presence Probe",
        bot_type="payment",
    )
    db.add(existing)
    db.commit()

    on_existing = client.patch(
        f"/api/v1/bots/{existing.id}",
        json={"name": "Probe Renamed", "owner_password": WRONG_PASSWORD},
    )
    on_missing = client.patch(
        "/api/v1/bots/987654",
        json={"name": "Probe Renamed", "owner_password": WRONG_PASSWORD},
    )

    assert on_existing.status_code == 403
    assert on_missing.status_code == 403
    # Authorization is decided before the target row is read, so a wrong proof
    # cannot be used to distinguish an existing target from a missing one.
    assert on_existing.json() == on_missing.json()
    assert on_existing.json()["detail"] == "Konfirmasi password OWNER gagal."

    db.refresh(existing)
    assert existing.name == "Presence Probe"


def test_correct_password_unlocks_covered_bot_registry_mutation(covered_env):
    client, db, _, _ = covered_env

    created = client.post(
        "/api/v1/bots",
        json={
            "bot_key": "unlocked",
            "name": "Unlocked Bot",
            "bot_type": "payment",
            "owner_password": OWNER_PASSWORD,
        },
    )

    assert created.status_code == 201, created.text
    bot_id = created.json()["data"]["id"]

    updated = client.patch(
        f"/api/v1/bots/{bot_id}",
        json={"name": "Unlocked Renamed", "owner_password": OWNER_PASSWORD},
    )

    assert updated.status_code == 200, updated.text
    assert updated.json()["data"]["name"] == "Unlocked Renamed"
    assert (
        db.scalar(
            select(BotRegistry).where(BotRegistry.id == bot_id)
        ).name
        == "Unlocked Renamed"
    )


def test_correct_password_unlocks_covered_bot_blocklist_mutation(covered_env):
    client, db, _, _ = covered_env

    blocked = client.post(
        "/api/v1/bot-blocklist/block",
        json={
            "user_id": 778899,
            "reason": "covered re-auth",
            "confirmation": "BLOCK",
            "owner_password": OWNER_PASSWORD,
        },
    )

    assert blocked.status_code == 200, blocked.text
    assert blocked.json()["data"]["is_blocked"] is True

    unblocked = client.post(
        "/api/v1/bot-blocklist/778899/unblock",
        json={
            "reason": "covered re-auth",
            "confirmation": "UNBLOCK",
            "owner_password": OWNER_PASSWORD,
        },
    )

    assert unblocked.status_code == 200, unblocked.text
    assert unblocked.json()["data"]["is_blocked"] is False
    db.rollback()


def test_admin_identity_cannot_use_covered_mutation(covered_env):
    client, db, _, admin = covered_env
    app.dependency_overrides[get_current_admin] = lambda: admin

    response = client.post(
        "/api/v1/bots",
        json={
            "bot_key": "admin-denied",
            "name": "Admin Denied",
            "bot_type": "payment",
            "owner_password": OWNER_PASSWORD,
        },
    )

    assert response.status_code == 403, response.text
    assert (
        db.scalar(select(BotRegistry).where(BotRegistry.bot_key == "admin-denied"))
        is None
    )


def test_reauth_throttle_still_applies_to_covered_mutation(covered_env):
    client, db, _, _ = covered_env
    payload = {
        "bot_key": "throttled",
        "name": "Throttled Bot",
        "bot_type": "payment",
    }

    for _ in range(5):
        assert (
            client.request(
                "POST",
                "/api/v1/bots",
                json={**payload, "owner_password": WRONG_PASSWORD},
            ).status_code
            == 403
        )

    blocked = client.request(
        "POST",
        "/api/v1/bots",
        json={**payload, "owner_password": OWNER_PASSWORD},
    )
    assert blocked.status_code == 403, blocked.text

    stale = datetime.now(timezone.utc) - timedelta(minutes=10)
    for attempt in db.scalars(
        select(AdminLoginAttempt).where(
            AdminLoginAttempt.identifier.like("reauth:%")
        )
    ).all():
        attempt.attempt_at = stale
    db.commit()

    allowed = client.request(
        "POST",
        "/api/v1/bots",
        json={**payload, "owner_password": OWNER_PASSWORD},
    )
    assert allowed.status_code == 201, allowed.text


def test_covered_password_is_never_persisted_or_audited(covered_env):
    client, db, _, _ = covered_env

    for method, path, payload in COVERED_MUTATIONS:
        client.request(
            method,
            path,
            json={**payload, "owner_password": WRONG_PASSWORD},
        )

    persisted = " ".join(
        [row.identifier for row in db.scalars(select(AdminLoginAttempt)).all()]
        + [
            f"{row.action} {row.description} {row.details}"
            for row in db.scalars(select(AuditLog)).all()
        ]
    )

    assert WRONG_PASSWORD not in persisted
    assert OWNER_PASSWORD not in persisted


def _seed_catalog_for_reauth(db) -> tuple[int, int, int, int]:
    from app.models import Capability, Product, ProductOffer, ProductPlan

    product = Product(slug="reauth-seed", name="Reauth Seed", description=None)
    db.add(product)
    db.flush()
    plan = ProductPlan(
        product_id=product.id,
        code="REAUTH",
        slug="reauth",
        name="Reauth Plan",
        description=None,
        sort_order=0,
    )
    db.add(plan)
    db.flush()
    capability = Capability(
        key="reauth_seed_cap", name="Reauth Seed", category="general"
    )
    db.add(capability)
    db.flush()
    offer = ProductOffer(
        plan_id=plan.id,
        slug="reauth-seed-offer",
        name="Reauth Seed Offer",
        offer_type="rental",
        duration_days=30,
    )
    db.add(offer)
    db.commit()
    return product.id, plan.id, capability.id, offer.id


def _seed_order_for_reauth(db) -> int:
    from app.models import (
        Capability,
        CommerceOrder,
        CommerceOrderItem,
        Customer,
        Product,
        ProductOffer,
        ProductPlan,
    )

    customer = Customer(telegram_user_id=7666099001)
    db.add(customer)
    db.flush()
    product = Product(slug="reauth-order", name="Reauth Order", description=None)
    db.add(product)
    db.flush()
    plan = ProductPlan(
        product_id=product.id,
        code="REAUTH",
        slug="reauth",
        name="Reauth Plan",
        description=None,
        sort_order=0,
    )
    db.add(plan)
    db.flush()
    offer = ProductOffer(
        plan_id=plan.id,
        slug="reauth-order-offer",
        name="Reauth Offer",
        offer_type="rental",
        duration_days=30,
    )
    db.add(offer)
    db.flush()
    order = CommerceOrder(
        order_reference="ORD-REAUTH-SEED-1",
        customer_id=customer.id,
        status="DRAFT",
        currency="IDR",
        subtotal_amount=50000,
        total_amount=50000,
        request_id="reauth-seed-1",
    )
    db.add(order)
    db.flush()
    db.add(
        CommerceOrderItem(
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
            offer_type="rental",
            duration_days=30,
            quantity=1,
            unit_amount=50000,
            line_total=50000,
        )
    )
    db.commit()
    return order.id


def test_catalog_wrong_password_response_does_not_reveal_target_existence(
    covered_env,
):
    client, db, _, _ = covered_env
    product_id, _, _, _ = _seed_catalog_for_reauth(db)

    on_existing = client.patch(
        f"/api/v1/catalog/manage/products/{product_id}",
        json={"name": "Probe Renamed", "owner_password": WRONG_PASSWORD},
    )
    on_missing = client.patch(
        "/api/v1/catalog/manage/products/987654",
        json={"name": "Probe Renamed", "owner_password": WRONG_PASSWORD},
    )

    assert on_existing.status_code == 403
    assert on_missing.status_code == 403
    assert on_existing.json() == on_missing.json()
    assert on_existing.json()["detail"] == "Konfirmasi password OWNER gagal."


def test_commerce_wrong_password_response_does_not_reveal_target_existence(
    covered_env,
):
    client, db, _, _ = covered_env
    order_id = _seed_order_for_reauth(db)

    on_existing = client.post(
        f"/api/v1/commerce/orders/{order_id}/submit",
        json={"owner_password": WRONG_PASSWORD},
    )
    on_missing = client.post(
        "/api/v1/commerce/orders/987654/submit",
        json={"owner_password": WRONG_PASSWORD},
    )

    assert on_existing.status_code == 403
    assert on_missing.status_code == 403
    assert on_existing.json() == on_missing.json()
    assert on_existing.json()["detail"] == "Konfirmasi password OWNER gagal."


def test_correct_password_unlocks_catalog_and_order_mutations(covered_env):
    client, db, _, _ = covered_env
    from app.models import Product

    created = client.post(
        "/api/v1/catalog/manage/products",
        json={
            "slug": "reauth-unlock",
            "name": "Reauth Unlock",
            "owner_password": OWNER_PASSWORD,
        },
    )
    assert created.status_code == 201, created.text
    product_id = created.json()["data"]["id"]

    renamed = client.patch(
        f"/api/v1/catalog/manage/products/{product_id}",
        json={"name": "Reauth Unlock v2", "owner_password": OWNER_PASSWORD},
    )
    assert renamed.status_code == 200, renamed.text
    assert renamed.json()["data"]["name"] == "Reauth Unlock v2"
    assert (
        db.scalar(select(Product).where(Product.id == product_id)).name
        == "Reauth Unlock v2"
    )

    order_id = _seed_order_for_reauth(db)
    submitted = client.post(
        f"/api/v1/commerce/orders/{order_id}/submit",
        json={"owner_password": OWNER_PASSWORD},
    )
    assert submitted.status_code == 200, submitted.text
    assert submitted.json()["data"]["status"] == "AWAITING_PAYMENT"

    cancelled = client.post(
        f"/api/v1/commerce/orders/{order_id}/cancel",
        json={"owner_password": OWNER_PASSWORD},
    )
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["data"]["status"] == "CANCELLED"


def test_catalog_service_never_receives_owner_password(covered_env, monkeypatch):
    client, db, _, _ = covered_env
    from app.services import catalog_manage_service

    seen: list[dict] = []
    original = catalog_manage_service.create_product

    def spy(db, *, owner, payload):
        seen.append(payload.model_dump())
        return original(db, owner=owner, payload=payload)

    monkeypatch.setattr(catalog_manage_service, "create_product", spy)
    response = client.post(
        "/api/v1/catalog/manage/products",
        json={
            "slug": "reauth-nosecret",
            "name": "Reauth Nosecret",
            "owner_password": OWNER_PASSWORD,
        },
    )
    assert response.status_code == 201, response.text
    assert seen and "owner_password" not in seen[0]
    assert OWNER_PASSWORD not in str(seen[0])
    assert WRONG_PASSWORD not in str(seen[0])


def _iter_api_routes(routes, prefix: str = ""):
    """Yield ``(path, APIRoute)`` for every route, including included routers.

    FastAPI keeps included routers as a lazy wrapper instead of flattening them
    into ``app.routes``, so the tree has to be walked explicitly.
    """
    from fastapi.routing import APIRoute

    for route in routes:
        if isinstance(route, APIRoute):
            yield prefix + route.path, route
            continue
        original = getattr(route, "original_router", None)
        if original is not None:
            context = getattr(route, "include_context", None)
            nested_prefix = getattr(context, "prefix", "") or ""
            yield from _iter_api_routes(original.routes, prefix + nested_prefix)
            continue
        nested = getattr(route, "routes", None)
        if nested:
            yield from _iter_api_routes(nested, prefix + getattr(route, "path", ""))


def _guarded_route_signatures() -> set[tuple[str, str]]:
    """Collect every API route whose handler calls the shared re-auth guard.

    The guard is a plain function call in the endpoint body, so introspecting the
    handler source is an exact, offline inventory of the covered surface. This is
    what makes the matrix below verifiable instead of a hand-maintained list.
    """
    import inspect

    signatures: set[tuple[str, str]] = set()
    for path, route in _iter_api_routes(app.routes):
        endpoint = inspect.unwrap(route.endpoint)
        try:
            source = inspect.getsource(endpoint)
        except (OSError, TypeError):  # pragma: no cover - defensive
            raise AssertionError(
                f"Cannot introspect handler for {path}; the guard inventory "
                "would silently be incomplete."
            )
        if "require_fresh_owner_password(" not in source:
            continue
        for method in route.methods:
            if method in {"HEAD", "OPTIONS"}:
                continue
            signatures.add((method, path))
    return signatures


def test_covered_matrix_matches_every_guarded_route():
    import re

    guarded = _guarded_route_signatures()
    matrix = {(method, path) for method, path, _ in COVERED_MUTATIONS}

    def as_pattern(path: str) -> re.Pattern[str]:
        # A matrix entry may use a concrete id (``4242``) or a literal code
        # (``TESTCODE``) where the route declares a path parameter, so every
        # non-empty segment is matched loosely and the route template decides the
        # real shape.
        body = "/".join(
            segment if segment == "" else "[^/]+" for segment in path.split("/")
        )
        return re.compile("^" + body + "$")

    unmatched_matrix = {
        entry
        for entry in matrix
        if not any(
            method == entry[0] and as_pattern(entry[1]).match(route_path)
            for method, route_path in guarded
        )
    }
    unmatched_guarded = {
        entry
        for entry in guarded
        if not any(
            entry[0] == method and as_pattern(matrix_path).match(entry[1])
            for method, matrix_path in matrix
        )
    }

    assert not unmatched_matrix, (
        "COVERED_MUTATIONS lists endpoints that are not guarded: "
        f"{sorted(unmatched_matrix)}"
    )
    assert not unmatched_guarded, (
        "Guarded endpoints missing from COVERED_MUTATIONS: "
        f"{sorted(unmatched_guarded)}"
    )
    assert len(guarded) == 63, sorted(guarded)


def test_commerce_global_methods_owner_reauth_and_audit(covered_env, monkeypatch):
    from app.core.config import settings
    from app.models import CommerceManualMethodSettings
    from app.auth.session import get_current_admin

    client, db, owner, admin = covered_env
    db.add(CommerceManualMethodSettings(id=1, qris_enabled=False, dana_enabled=False))
    db.commit()
    monkeypatch.setattr(settings, "commerce_manual_allowed_offers", "real-product:offer")
    monkeypatch.setattr(settings, "commerce_manual_qris_instructions", "Synthetic QRIS")
    monkeypatch.setattr(settings, "commerce_manual_qris_image_url", "https://example.test/qris.png")
    monkeypatch.setattr(settings, "commerce_manual_dana_instructions", "Synthetic DANA")
    path = "/api/v1/commerce/payment-methods"
    payload = {
        "qris_enabled": True, "dana_enabled": False,
        "confirmation": "UBAH", "reason": "Owner mengaktifkan QRIS",
        "owner_password": OWNER_PASSWORD,
    }

    app.dependency_overrides[get_current_admin] = lambda: admin
    assert client.get(path).status_code == 403
    assert client.put(path, json=payload).status_code == 403

    app.dependency_overrides[get_current_admin] = lambda: owner
    assert client.get(path).json()["data"]["qris_enabled"] is False
    assert client.put(path, json={**payload, "owner_password": WRONG_PASSWORD}).status_code == 403
    assert db.get(CommerceManualMethodSettings, 1).qris_enabled is False
    assert client.put(path, json={**payload, "confirmation": "NO"}).status_code == 422

    response = client.put(path, json=payload)
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["qris_available"] is True
    assert data["dana_enabled"] is False
    assert data["gateway_available"] is False
    assert db.scalar(select(AuditLog).where(AuditLog.action == "commerce.payment_methods.update")).details["before"]["QRIS"] is False
    assert client.put(path, json=payload).status_code == 200
    assert len(db.scalars(select(AuditLog).where(AuditLog.action == "commerce.payment_methods.update")).all()) == 1

    monkeypatch.setattr(settings, "commerce_manual_qris_image_url", "http://insecure.test/qris.png")
    assert client.put(path, json=payload).status_code == 409
    assert client.get(path).json()["data"]["qris_available"] is False
    # Turning a method OFF remains possible after its destination becomes invalid.
    assert client.put(path, json={**payload, "qris_enabled": False}).status_code == 200
