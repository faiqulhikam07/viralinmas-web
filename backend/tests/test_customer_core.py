import os

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault(
    "DATABASE_URL",
    "sqlite+pysqlite:///:memory:",
)

from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth.session import get_current_admin
from app.db.session import get_db
from app.main import app
from app.models import (
    AdminPermission,
    AdminPermissionName,
    AdminRole,
    AdminUser,
    Customer,
    PaymentUser,
)
from app.services import customer_read_service as service


def make_session() -> Session:
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Customer.metadata.create_all(
        engine,
        tables=[
            Customer.__table__,
            AdminUser.__table__,
            AdminPermission.__table__,
        ],
    )

    return Session(engine)


OWNER = AdminUser(
    id=3001,
    username="customer-owner",
    password_hash="fake",
    role=AdminRole.OWNER,
    is_active=True,
)
ADMIN = AdminUser(
    id=3002,
    username="customer-admin",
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


def grant_customer_read(db: Session, *, admin_id: int = ADMIN.id) -> None:
    db.add(
        AdminPermission(
            admin_user_id=admin_id,
            permission=AdminPermissionName.CUSTOMERS_READ.value,
        )
    )
    db.commit()


def seed_customer(
    db: Session,
    *,
    telegram_user_id: int,
    telegram_username: str | None = "snapshot_user",
    email: str | None = None,
) -> Customer:
    customer = Customer(
        telegram_user_id=telegram_user_id,
        telegram_username=telegram_username,
        email=email,
    )
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return customer


# ── Model / DB ───────────────────────────────────────────────────────


def test_customer_persists_with_identity_fields() -> None:
    with make_session() as db:
        customer = seed_customer(
            db,
            telegram_user_id=7123456789,
            telegram_username="qa_customer",
            email="qa@example.com",
        )

        assert customer.id is not None
        assert customer.telegram_user_id == 7123456789
        assert customer.telegram_username == "qa_customer"
        assert customer.email == "qa@example.com"
        assert customer.is_active is True
        assert customer.created_at is not None
        assert customer.updated_at is not None


def test_customer_supports_realistic_large_telegram_id() -> None:
    with make_session() as db:
        # Real Telegram IDs exceed 32-bit int range.
        customer = seed_customer(db, telegram_user_id=7876543210)
        assert customer.telegram_user_id == 7876543210


def test_duplicate_telegram_user_id_rejected() -> None:
    with make_session() as db:
        seed_customer(db, telegram_user_id=7555000111)

        duplicate = Customer(telegram_user_id=7555000111)
        db.add(duplicate)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
        else:
            raise AssertionError("duplicate telegram_user_id was accepted")


def test_username_not_authoritative_and_nullable() -> None:
    with make_session() as db:
        first = seed_customer(
            db, telegram_user_id=7555000222, telegram_username="shared_name"
        )
        second = seed_customer(
            db, telegram_user_id=7555000333, telegram_username="shared_name"
        )
        third = seed_customer(db, telegram_user_id=7555000444, telegram_username=None)

        assert first.id != second.id
        assert third.telegram_username is None
        assert third.email is None


# ── Service ──────────────────────────────────────────────────────────


def test_service_list_is_deterministic() -> None:
    with make_session() as db:
        seed_customer(db, telegram_user_id=7555000555)
        seed_customer(db, telegram_user_id=7555000666)

        first = [c.telegram_user_id for c in service.list_customers(db)]
        second = [c.telegram_user_id for c in service.list_customers(db)]

        assert first == sorted(first)
        assert first == second
        assert first == [7555000555, 7555000666]


def test_service_get_by_id_and_telegram_id() -> None:
    with make_session() as db:
        customer = seed_customer(db, telegram_user_id=7555000777)

        assert service.get_customer(db, customer.id).telegram_user_id == 7555000777
        assert (
            service.get_customer_by_telegram_id(db, 7555000777).id
            == customer.id
        )


def test_service_nonexistent_returns_none() -> None:
    with make_session() as db:
        assert service.get_customer(db, 999999) is None
        assert service.get_customer_by_telegram_id(db, 999999) is None


# ── API ──────────────────────────────────────────────────────────────


def test_owner_list_and_detail_return_200() -> None:
    with make_session() as db:
        customer = seed_customer(db, telegram_user_id=7555000888)
        client = make_client(db)
        try:
            listed = client.get("/api/v1/customers")
            assert listed.status_code == 200
            assert any(
                item["telegram_user_id"] == 7555000888
                for item in listed.json()["data"]
            )

            detail = client.get(f"/api/v1/customers/{customer.id}")
            assert detail.status_code == 200
            assert detail.json()["data"]["telegram_user_id"] == 7555000888
        finally:
            teardown()


def test_admin_list_and_detail_return_200_with_customers_read() -> None:
    with make_session() as db:
        customer = seed_customer(db, telegram_user_id=7555000999)
        grant_customer_read(db)
        client = make_client(db, as_user=ADMIN)
        try:
            assert client.get("/api/v1/customers").status_code == 200
            assert (
                client.get(f"/api/v1/customers/{customer.id}").status_code
                == 200
            )
        finally:
            teardown()


def test_admin_without_customers_read_returns_403() -> None:
    with make_session() as db:
        customer = seed_customer(db, telegram_user_id=7555001000)
        client = make_client(db, as_user=ADMIN)
        try:
            assert client.get("/api/v1/customers").status_code == 403
            assert client.get(f"/api/v1/customers/{customer.id}").status_code == 403
        finally:
            teardown()


def test_anonymous_customer_endpoints_return_401() -> None:
    with make_session() as db:
        seed_customer(db, telegram_user_id=7555001010)
        client = make_anonymous_client(db)
        try:
            assert client.get("/api/v1/customers").status_code == 401
            assert client.get("/api/v1/customers/1").status_code == 401
        finally:
            teardown()


def test_nonexistent_customer_detail_returns_404() -> None:
    with make_session() as db:
        client = make_client(db)
        try:
            response = client.get("/api/v1/customers/999999")
            assert response.status_code == 404
        finally:
            teardown()


def test_customer_response_contains_no_secret_fields() -> None:
    with make_session() as db:
        customer = seed_customer(db, telegram_user_id=7555001111)
        client = make_client(db)
        try:
            payload = client.get(f"/api/v1/customers/{customer.id}").json()["data"]
            assert set(payload.keys()) == {
                "id",
                "telegram_user_id",
                "telegram_username",
                "email",
                "is_active",
                "created_at",
                "updated_at",
            }
        finally:
            teardown()


# ── Boundary ─────────────────────────────────────────────────────────


def test_customer_table_is_distinct_from_payment_bot_users() -> None:
    assert Customer.__tablename__ == "customers"
    assert Customer.__tablename__ != PaymentUser.__tablename__
    assert "telegram_user_id" in Customer.__table__.columns
    assert "password_hash" not in Customer.__table__.columns
    assert "password" not in Customer.__table__.columns


def test_customer_lookup_never_falls_back_to_payment_users() -> None:
    with make_session() as db:
        assert service.get_customer_by_telegram_id(db, 990000001) is None
