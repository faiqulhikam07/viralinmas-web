import os

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault(
    "DATABASE_URL",
    "sqlite+pysqlite:///:memory:",
)

from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import JSON, MetaData, create_engine
from sqlalchemy.dialects.postgresql import JSONB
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
    Capability,
    PlanCapability,
    Product,
    ProductOffer,
    ProductPlan,
)


def make_session() -> Session:
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    metadata = MetaData()
    for model in (
        Product,
        ProductPlan,
        Capability,
        PlanCapability,
        ProductOffer,
        AdminUser,
        AdminLoginAttempt,
        AuditLog,
    ):
        table = model.__table__.to_metadata(metadata)
        for column in table.columns:
            if isinstance(column.type, JSONB):
                column.type = JSON()
    metadata.create_all(engine)

    return Session(engine)


OWNER_PASSWORD = "SyntheticCatalogOwner12345!"


OWNER = AdminUser(
    id=2001,
    username="catalog-owner",
    password_hash=hash_password(OWNER_PASSWORD),
    role=AdminRole.OWNER,
    is_active=True,
)


def auth_json(payload: dict) -> dict:
    return {**payload, "owner_password": OWNER_PASSWORD}
ADMIN = AdminUser(
    id=2002,
    username="catalog-admin",
    password_hash="fake",
    role=AdminRole.ADMIN,
    is_active=True,
)


def make_client(db: Session, *, as_user=OWNER) -> TestClient:
    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_admin] = lambda: as_user

    return TestClient(app, raise_server_exceptions=False)


def make_anonymous_client(db: Session) -> TestClient:
    def override_get_db():
        yield db

    def override_anonymous():
        raise HTTPException(status_code=401, detail="Belum login.")

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_admin] = override_anonymous

    return TestClient(app, raise_server_exceptions=False)


def teardown() -> None:
    app.dependency_overrides.clear()


# ── Product ──────────────────────────────────────────────────────────


def test_owner_can_create_and_update_product() -> None:
    with make_session() as db:
        client = make_client(db)
        try:
            created = client.post(
                "/api/v1/catalog/manage/products",
                json=auth_json({
                    "slug": "qa-widget",
                    "name": "QA Widget",
                    "description": "Widget for QA",
                }),
            )
            assert created.status_code == 201
            assert created.json()["data"]["slug"] == "qa-widget"

            product_id = created.json()["data"]["id"]

            updated = client.patch(
                f"/api/v1/catalog/manage/products/{product_id}",
                json=auth_json({"name": "QA Widget v2"}),
            )
            assert updated.status_code == 200
            assert updated.json()["data"]["name"] == "QA Widget v2"
            # Stable identifier protected.
            assert updated.json()["data"]["slug"] == "qa-widget"
        finally:
            teardown()


def test_product_slug_conflict_returns_409() -> None:
    with make_session() as db:
        client = make_client(db)
        try:
            first = client.post(
                "/api/v1/catalog/manage/products",
                json=auth_json({"slug": "dup-slug", "name": "First"}),
            )
            assert first.status_code == 201

            second = client.post(
                "/api/v1/catalog/manage/products",
                json=auth_json({"slug": "dup-slug", "name": "Second"}),
            )
            assert second.status_code == 409
        finally:
            teardown()


def test_product_deactivate_hides_from_public_and_reactivate_restores() -> None:
    with make_session() as db:
        client = make_client(db)
        try:
            created = client.post(
                "/api/v1/catalog/manage/products",
                json=auth_json({"slug": "toggle-me", "name": "Toggle Me"}),
            )
            product_id = created.json()["data"]["id"]

            listed = client.get("/api/v1/catalog/products")
            assert "toggle-me" in [
                item["slug"] for item in listed.json()["data"]["products"]
            ]

            deactivated = client.post(
                f"/api/v1/catalog/manage/products/{product_id}/lifecycle",
                json=auth_json({"is_active": False}),
            )
            assert deactivated.status_code == 200
            assert deactivated.json()["data"]["is_active"] is False

            listed = client.get("/api/v1/catalog/products")
            assert "toggle-me" not in [
                item["slug"] for item in listed.json()["data"]["products"]
            ]
            assert client.get("/api/v1/catalog/products/toggle-me").status_code == 404

            reactivated = client.post(
                f"/api/v1/catalog/manage/products/{product_id}/lifecycle",
                json=auth_json({"is_active": True}),
            )
            assert reactivated.json()["data"]["is_active"] is True

            assert client.get("/api/v1/catalog/products/toggle-me").status_code == 200
        finally:
            teardown()


def test_admin_can_read_but_cannot_mutate_product() -> None:
    with make_session() as db:
        owner_client = make_client(db)
        try:
            created = owner_client.post(
                "/api/v1/catalog/manage/products",
                json=auth_json({"slug": "readable", "name": "Readable"}),
            )
            assert created.status_code == 201
        finally:
            teardown()

        admin_client = make_client(db, as_user=ADMIN)
        try:
            listed = admin_client.get("/api/v1/catalog/manage/products")
            assert listed.status_code == 200
            assert any(
                item["slug"] == "readable"
                for item in listed.json()["data"]
            )

            denied = admin_client.post(
                "/api/v1/catalog/manage/products",
                json=auth_json({"slug": "nope", "name": "Nope"}),
            )
            assert denied.status_code == 403
        finally:
            teardown()


def test_anonymous_manage_endpoint_returns_401() -> None:
    with make_session() as db:
        client = make_anonymous_client(db)
        try:
            response = client.get("/api/v1/catalog/manage/products")
            assert response.status_code == 401
        finally:
            teardown()


def test_product_mutations_are_audited() -> None:
    with make_session() as db:
        client = make_client(db)
        try:
            created = client.post(
                "/api/v1/catalog/manage/products",
                json=auth_json({"slug": "audited", "name": "Audited"}),
            )
            product_id = created.json()["data"]["id"]
            client.patch(
                f"/api/v1/catalog/manage/products/{product_id}",
                json=auth_json({"name": "Audited v2"}),
            )
            client.post(
                f"/api/v1/catalog/manage/products/{product_id}/lifecycle",
                json=auth_json({"is_active": False}),
            )

            actions = [
                row.action
                for row in db.query(AuditLog)
                .filter(AuditLog.resource_type == "product")
                .order_by(AuditLog.id)
                .all()
            ]
            assert actions == [
                "catalog.product.create",
                "catalog.product.update",
                "catalog.product.deactivate",
            ]
        finally:
            teardown()


# ── Plan ─────────────────────────────────────────────────────────────


def _create_product(client: TestClient, slug: str = "plan-parent") -> int:
    response = client.post(
        "/api/v1/catalog/manage/products",
        json=auth_json({"slug": slug, "name": slug}),
    )
    assert response.status_code == 201
    return response.json()["data"]["id"]


def test_plan_create_update_sort_and_lifecycle() -> None:
    with make_session() as db:
        client = make_client(db)
        try:
            product_id = _create_product(client)

            created = client.post(
                "/api/v1/catalog/manage/plans",
                json=auth_json({
                    "product_id": product_id,
                    "code": "STARTER",
                    "slug": "starter",
                    "name": "Starter",
                    "sort_order": 5,
                }),
            )
            assert created.status_code == 201
            plan_id = created.json()["data"]["id"]

            updated = client.patch(
                f"/api/v1/catalog/manage/plans/{plan_id}",
                json=auth_json({"name": "Starter Plus", "sort_order": 1}),
            )
            assert updated.status_code == 200
            assert updated.json()["data"]["sort_order"] == 1
            # Stable identifiers protected.
            assert updated.json()["data"]["code"] == "STARTER"
            assert updated.json()["data"]["slug"] == "starter"

            deactivated = client.post(
                f"/api/v1/catalog/manage/plans/{plan_id}/lifecycle",
                json=auth_json({"is_active": False}),
            )
            assert deactivated.json()["data"]["is_active"] is False

            reactivated = client.post(
                f"/api/v1/catalog/manage/plans/{plan_id}/lifecycle",
                json=auth_json({"is_active": True}),
            )
            assert reactivated.json()["data"]["is_active"] is True
            assert reactivated.json()["data"]["changed"] is True
        finally:
            teardown()


def test_plan_create_rejects_unknown_product() -> None:
    with make_session() as db:
        client = make_client(db)
        try:
            response = client.post(
                "/api/v1/catalog/manage/plans",
                json=auth_json({
                    "product_id": 999999,
                    "code": "GHOST",
                    "slug": "ghost",
                    "name": "Ghost",
                }),
            )
            assert response.status_code == 404
        finally:
            teardown()


def test_inactive_plan_excluded_from_public_detail() -> None:
    with make_session() as db:
        client = make_client(db)
        try:
            product_id = _create_product(client, slug="plan-visibility")
            created = client.post(
                "/api/v1/catalog/manage/plans",
                json=auth_json({
                    "product_id": product_id,
                    "code": "HIDDEN",
                    "slug": "hidden",
                    "name": "Hidden",
                }),
            )
            plan_id = created.json()["data"]["id"]

            detail = client.get("/api/v1/catalog/products/plan-visibility")
            assert [plan["code"] for plan in detail.json()["data"]["plans"]] == [
                "HIDDEN"
            ]

            client.post(
                f"/api/v1/catalog/manage/plans/{plan_id}/lifecycle",
                json=auth_json({"is_active": False}),
            )
            detail = client.get("/api/v1/catalog/products/plan-visibility")
            assert detail.json()["data"]["plans"] == []

            client.post(
                f"/api/v1/catalog/manage/plans/{plan_id}/lifecycle",
                json=auth_json({"is_active": True}),
            )
            detail = client.get("/api/v1/catalog/products/plan-visibility")
            assert [plan["code"] for plan in detail.json()["data"]["plans"]] == [
                "HIDDEN"
            ]
        finally:
            teardown()


# ── Capability ───────────────────────────────────────────────────────


def _create_plan(client: TestClient, product_id: int, code: str = "CAP") -> int:
    response = client.post(
        "/api/v1/catalog/manage/plans",
        json=auth_json({
            "product_id": product_id,
            "code": code,
            "slug": code.lower(),
            "name": code,
        }),
    )
    assert response.status_code == 201
    return response.json()["data"]["id"]


def test_capability_crud_assignment_and_public_filtering() -> None:
    with make_session() as db:
        client = make_client(db)
        try:
            product_id = _create_product(client, slug="cap-product")
            plan_id = _create_plan(client, product_id)

            created = client.post(
                "/api/v1/catalog/manage/capabilities",
                json=auth_json({
                    "key": "qa_feature",
                    "name": "QA Feature",
                    "category": "general",
                }),
            )
            assert created.status_code == 201
            capability_id = created.json()["data"]["id"]

            updated = client.patch(
                f"/api/v1/catalog/manage/capabilities/{capability_id}",
                json=auth_json({"name": "QA Feature v2", "is_customer_facing": False}),
            )
            assert updated.json()["data"]["name"] == "QA Feature v2"
            assert updated.json()["data"]["key"] == "qa_feature"

            assigned = client.post(
                f"/api/v1/catalog/manage/plans/{plan_id}/capabilities",
                json=auth_json({"capability_id": capability_id}),
            )
            assert assigned.status_code == 200
            assert assigned.json()["data"]["enabled"] is True

            # Duplicate assignment is idempotent.
            again = client.post(
                f"/api/v1/catalog/manage/plans/{plan_id}/capabilities",
                json=auth_json({"capability_id": capability_id}),
            )
            assert again.status_code == 200
            assert again.json()["data"]["changed"] is False

            # Non-customer-facing capability excluded from public detail.
            detail = client.get("/api/v1/catalog/products/cap-product")
            assert detail.json()["data"]["plans"][0]["capabilities"] == []

            client.patch(
                f"/api/v1/catalog/manage/capabilities/{capability_id}",
                json=auth_json({"is_customer_facing": True}),
            )
            detail = client.get("/api/v1/catalog/products/cap-product")
            assert [cap["key"] for cap in detail.json()["data"]["plans"][0]["capabilities"]] == [
                "qa_feature"
            ]

            # Disabled assignment excluded from public detail.
            disabled = client.patch(
                f"/api/v1/catalog/manage/plans/{plan_id}/capabilities/{capability_id}",
                json=auth_json({"enabled": False}),
            )
            assert disabled.json()["data"]["enabled"] is False
            detail = client.get("/api/v1/catalog/products/cap-product")
            assert detail.json()["data"]["plans"][0]["capabilities"] == []
        finally:
            teardown()


def test_capability_key_conflict_returns_409() -> None:
    with make_session() as db:
        client = make_client(db)
        try:
            first = client.post(
                "/api/v1/catalog/manage/capabilities",
                json=auth_json({"key": "dup_key", "name": "A", "category": "general"}),
            )
            assert first.status_code == 201
            second = client.post(
                "/api/v1/catalog/manage/capabilities",
                json=auth_json({"key": "dup_key", "name": "B", "category": "general"}),
            )
            assert second.status_code == 409
        finally:
            teardown()


def test_capability_mutations_are_audited() -> None:
    with make_session() as db:
        client = make_client(db)
        try:
            product_id = _create_product(client, slug="cap-audit")
            plan_id = _create_plan(client, product_id, code="AUD")
            created = client.post(
                "/api/v1/catalog/manage/capabilities",
                json=auth_json({"key": "audit_cap", "name": "Audit", "category": "general"}),
            )
            capability_id = created.json()["data"]["id"]
            client.post(
                f"/api/v1/catalog/manage/plans/{plan_id}/capabilities",
                json=auth_json({"capability_id": capability_id}),
            )
            client.patch(
                f"/api/v1/catalog/manage/plans/{plan_id}/capabilities/{capability_id}",
                json=auth_json({"enabled": False}),
            )

            actions = [
                row.action
                for row in db.query(AuditLog)
                .filter(AuditLog.resource_type == "plan_capability")
                .order_by(AuditLog.id)
                .all()
            ]
            assert actions == [
                "catalog.plan_capability.assign",
                "catalog.plan_capability.disable",
            ]
        finally:
            teardown()


# ── Offer ────────────────────────────────────────────────────────────


def test_offer_crud_lifecycle_and_public_filtering() -> None:
    with make_session() as db:
        client = make_client(db)
        try:
            product_id = _create_product(client, slug="offer-product")
            plan_id = _create_plan(client, product_id, code="OFF")

            created = client.post(
                "/api/v1/catalog/manage/offers",
                json=auth_json({
                    "plan_id": plan_id,
                    "slug": "offer-product-rental",
                    "name": "Rental",
                    "offer_type": "rental",
                    "duration_days": 30,
                }),
            )
            assert created.status_code == 201
            offer_id = created.json()["data"]["id"]

            updated = client.patch(
                f"/api/v1/catalog/manage/offers/{offer_id}",
                json=auth_json({"name": "Rental Bulanan"}),
            )
            assert updated.json()["data"]["name"] == "Rental Bulanan"
            assert updated.json()["data"]["slug"] == "offer-product-rental"

            detail = client.get("/api/v1/catalog/products/offer-product")
            assert [offer["slug"] for offer in detail.json()["data"]["plans"][0]["offers"]] == [
                "offer-product-rental"
            ]

            client.post(
                f"/api/v1/catalog/manage/offers/{offer_id}/lifecycle",
                json=auth_json({"is_active": False}),
            )
            detail = client.get("/api/v1/catalog/products/offer-product")
            assert detail.json()["data"]["plans"][0]["offers"] == []

            client.post(
                f"/api/v1/catalog/manage/offers/{offer_id}/lifecycle",
                json=auth_json({"is_active": True}),
            )
            detail = client.get("/api/v1/catalog/products/offer-product")
            assert [offer["slug"] for offer in detail.json()["data"]["plans"][0]["offers"]] == [
                "offer-product-rental"
            ]
        finally:
            teardown()


def test_offer_create_rejects_unknown_plan_and_bad_duration() -> None:
    with make_session() as db:
        client = make_client(db)
        try:
            missing = client.post(
                "/api/v1/catalog/manage/offers",
                json=auth_json({
                    "plan_id": 999999,
                    "slug": "ghost-offer",
                    "name": "Ghost",
                    "offer_type": "rental",
                    "duration_days": 30,
                }),
            )
            assert missing.status_code == 404

            product_id = _create_product(client, slug="offer-parent")
            plan_id = _create_plan(client, product_id, code="DUR")
            bad = client.post(
                "/api/v1/catalog/manage/offers",
                json=auth_json({
                    "plan_id": plan_id,
                    "slug": "bad-duration",
                    "name": "Bad",
                    "offer_type": "rental",
                    "duration_days": 0,
                }),
            )
            assert bad.status_code == 422
        finally:
            teardown()
