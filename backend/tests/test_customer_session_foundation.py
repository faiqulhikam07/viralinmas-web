from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import MetaData, create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth.session import hash_session_token
from app.db.session import get_db
from app.main import app
from app.models import (
    AdminRole,
    AdminSession,
    AdminUser,
    Customer,
    CustomerSession,
)
from app.services.customer_session_service import (
    create_customer_session,
    get_customer_session,
)


def make_session() -> Session:
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    metadata = MetaData()
    for model in (AdminUser, AdminSession, Customer, CustomerSession):
        model.__table__.to_metadata(metadata)
    metadata.create_all(engine)
    return Session(engine)


OWNER = AdminUser(
    id=7101,
    username="session-owner",
    password_hash="fake",
    role=AdminRole.OWNER,
    is_active=True,
)


def seed_customer(db: Session, telegram_user_id: int) -> Customer:
    customer = Customer(telegram_user_id=telegram_user_id)
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return customer


def make_client(db: Session) -> TestClient:
    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app, raise_server_exceptions=False)


def teardown() -> None:
    app.dependency_overrides.clear()


def test_customer_session_hashes_raw_token_and_resolves_customer() -> None:
    with make_session() as db:
        customer = seed_customer(db, 8100000001)
        session, raw_token, _ = create_customer_session(db, customer)

        assert raw_token != session.token_hash
        assert len(session.token_hash) == 64
        assert get_customer_session(db, raw_token).customer_id == customer.id


def test_customer_session_token_hash_is_unique() -> None:
    with make_session() as db:
        customer = seed_customer(db, 8100000007)
        token_hash = hash_session_token("duplicate")
        expires_at = datetime.now(timezone.utc) + timedelta(hours=1)
        db.add_all(
            [
                CustomerSession(
                    customer_id=customer.id,
                    token_hash=token_hash,
                    expires_at=expires_at,
                ),
                CustomerSession(
                    customer_id=customer.id,
                    token_hash=token_hash,
                    expires_at=expires_at,
                ),
            ]
        )
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
        else:
            raise AssertionError("duplicate customer session token hash accepted")


def test_expired_revoked_and_unknown_sessions_are_rejected() -> None:
    with make_session() as db:
        customer = seed_customer(db, 8100000002)
        expired = CustomerSession(
            customer_id=customer.id,
            token_hash=hash_session_token("expired"),
            expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),
        )
        revoked = CustomerSession(
            customer_id=customer.id,
            token_hash=hash_session_token("revoked"),
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
            revoked_at=datetime.now(timezone.utc),
        )
        db.add_all([expired, revoked])
        db.commit()

        client = make_client(db)
        try:
            assert client.get(
                "/api/v1/customer/me",
                cookies={"viralinmas_customer_session": "expired"},
            ).status_code == 401
            assert client.get(
                "/api/v1/customer/me",
                cookies={"viralinmas_customer_session": "revoked"},
            ).status_code == 401
            assert client.get(
                "/api/v1/customer/me",
                cookies={"viralinmas_customer_session": "unknown"},
            ).status_code == 401
        finally:
            teardown()


def test_customer_me_returns_only_authenticated_customer() -> None:
    with make_session() as db:
        first = seed_customer(db, 8100000003)
        second = seed_customer(db, 8100000004)
        _, first_token, _ = create_customer_session(db, first)
        _, second_token, _ = create_customer_session(db, second)
        client = make_client(db)
        try:
            first_response = client.get(
                "/api/v1/customer/me",
                params={"customer_id": second.id},
                cookies={"viralinmas_customer_session": first_token},
            )
            second_response = client.get(
                "/api/v1/customer/me",
                cookies={"viralinmas_customer_session": second_token},
            )
            assert first_response.status_code == 200
            assert first_response.json()["data"]["id"] == first.id
            assert second_response.json()["data"]["id"] == second.id
            assert "token" not in first_response.json()["data"]
            assert "token_hash" not in first_response.json()["data"]
        finally:
            teardown()


def test_admin_and_customer_cookie_boundaries_are_separate() -> None:
    with make_session() as db:
        customer = seed_customer(db, 8100000005)
        _, customer_token, _ = create_customer_session(db, customer)
        admin_token = "admin-boundary-token"
        owner = AdminUser(
            id=OWNER.id,
            username=OWNER.username,
            password_hash=OWNER.password_hash,
            role=OWNER.role,
            is_active=True,
        )
        db.add(owner)
        db.add(
            AdminSession(
                admin_user_id=OWNER.id,
                token_hash=hash_session_token(admin_token),
                expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
            )
        )
        db.commit()
        client = make_client(db)
        try:
            customer_with_admin_cookie = client.get(
                "/api/v1/customer/me",
                cookies={"viralinmas_session": admin_token},
            )
            admin_with_customer_cookie = client.get(
                "/api/v1/auth/me",
                cookies={"viralinmas_customer_session": customer_token},
            )
            assert customer_with_admin_cookie.status_code == 401
            assert admin_with_customer_cookie.status_code == 401
        finally:
            teardown()


def test_logout_revokes_customer_session_and_does_not_revoke_admin_session() -> None:
    with make_session() as db:
        customer = seed_customer(db, 8100000006)
        _, customer_token, _ = create_customer_session(db, customer)
        admin_token = "admin-logout-boundary"
        owner = AdminUser(
            id=OWNER.id,
            username=OWNER.username,
            password_hash=OWNER.password_hash,
            role=OWNER.role,
            is_active=True,
        )
        db.add(owner)
        admin_session = AdminSession(
            admin_user_id=OWNER.id,
            token_hash=hash_session_token(admin_token),
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        )
        db.add(admin_session)
        db.commit()
        client = make_client(db)
        try:
            logout = client.post(
                "/api/v1/customer/auth/logout",
                cookies={"viralinmas_customer_session": customer_token},
            )
            assert logout.status_code == 200
            assert "viralinmas_customer_session=" in logout.headers["set-cookie"]
            assert client.get(
                "/api/v1/customer/me",
                cookies={"viralinmas_customer_session": customer_token},
            ).status_code == 401
            assert db.scalar(
                select(AdminSession).where(AdminSession.id == admin_session.id)
            ).revoked_at is None
        finally:
            teardown()


def test_customer_me_without_cookie_is_unauthorized() -> None:
    with make_session() as db:
        client = make_client(db)
        try:
            assert client.get("/api/v1/customer/me").status_code == 401
        finally:
            teardown()
