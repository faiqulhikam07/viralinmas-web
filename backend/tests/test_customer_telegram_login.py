from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, MetaData, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth.session import hash_session_token
from app.core.config import settings
from app.db.session import get_db
from app.main import app
from app.models import (
    AdminLoginAttempt,
    AdminRole,
    AdminSession,
    AdminUser,
    Customer,
    CustomerSession,
    CustomerTelegramLoginRequest,
    CustomerTelegramLoginRequestStatus,
)
from app.services.customer_session_service import (
    create_customer_session,
    get_customer_session,
)
from app.services.customer_telegram_login_service import (
    CustomerTelegramLoginInactiveCustomerError,
    CustomerTelegramLoginRequestConflictError,
    CustomerTelegramLoginRequestExpiredError,
    CustomerTelegramLoginRequestNotFoundError,
    CustomerTelegramLoginRequestNotReadyError,
    create_customer_telegram_login_request,
    exchange_customer_telegram_login_request,
    hash_customer_telegram_challenge,
    verify_customer_telegram_login_request,
)


def make_session() -> Session:
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    metadata = MetaData()
    for model in (
        AdminLoginAttempt,
        AdminUser,
        AdminSession,
        Customer,
        CustomerSession,
        CustomerTelegramLoginRequest,
    ):
        model.__table__.to_metadata(metadata)
    metadata.create_all(engine)
    return Session(engine)


OWNER = AdminUser(
    id=7101,
    username="telegram-login-owner",
    password_hash="fake",
    role=AdminRole.OWNER,
    is_active=True,
)


def seed_customer(db: Session, telegram_user_id: int, is_active: bool = True) -> Customer:
    customer = Customer(
        telegram_user_id=telegram_user_id,
        telegram_username=f"user_{telegram_user_id}",
        is_active=is_active,
    )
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


class TestLoginRequestLifecycle:
    def test_raw_challenge_not_stored(self) -> None:
        with make_session() as db:
            request, challenge, expires_at = create_customer_telegram_login_request(db)
            assert request.challenge_hash == hash_customer_telegram_challenge(challenge)
            assert request.challenge_hash != challenge

    def test_challenge_hash_unique(self) -> None:
        with make_session() as db:
            request1, challenge1, _ = create_customer_telegram_login_request(db)
            assert len(request1.challenge_hash) == 64
            request2, challenge2, _ = create_customer_telegram_login_request(db)
            assert request1.challenge_hash != request2.challenge_hash

    def test_request_expires(self) -> None:
        with make_session() as db:
            now = datetime.now(timezone.utc)
            request = CustomerTelegramLoginRequest(
                challenge_hash=hash_customer_telegram_challenge("expired-challenge"),
                status=CustomerTelegramLoginRequestStatus.PENDING,
                expires_at=now - timedelta(minutes=1),
            )
            db.add(request)
            db.commit()
            with pytest.raises(CustomerTelegramLoginRequestExpiredError):
                verify_customer_telegram_login_request(
                    db, "expired-challenge", telegram_user_id=999
                )

    def test_pending_exchange_rejected(self) -> None:
        with make_session() as db:
            _, challenge, _ = create_customer_telegram_login_request(db)
            with pytest.raises(CustomerTelegramLoginRequestNotReadyError):
                exchange_customer_telegram_login_request(db, challenge)

    def test_trusted_verify_binds_telegram_identity(self) -> None:
        with make_session() as db:
            _, challenge, _ = create_customer_telegram_login_request(db)
            request = verify_customer_telegram_login_request(
                db, challenge, telegram_user_id=123456, telegram_username="test_user"
            )
            assert request.status == CustomerTelegramLoginRequestStatus.VERIFIED
            assert request.verified_telegram_user_id == 123456
            assert request.verified_telegram_username == "test_user"
            assert request.verified_at is not None

    def test_conflicting_proof_rejected(self) -> None:
        with make_session() as db:
            _, challenge, _ = create_customer_telegram_login_request(db)
            verify_customer_telegram_login_request(
                db, challenge, telegram_user_id=111111
            )
            with pytest.raises(CustomerTelegramLoginRequestConflictError):
                verify_customer_telegram_login_request(
                    db, challenge, telegram_user_id=222222
                )

    def test_exact_verification_replay_is_idempotent(self) -> None:
        with make_session() as db:
            _, challenge, _ = create_customer_telegram_login_request(db)
            first = verify_customer_telegram_login_request(
                db,
                challenge,
                telegram_user_id=222333,
                telegram_username="same_user",
            )
            first_verified_at = first.verified_at

            replay = verify_customer_telegram_login_request(
                db,
                challenge,
                telegram_user_id=222333,
                telegram_username="same_user",
            )

            assert replay.id == first.id
            assert replay.status == CustomerTelegramLoginRequestStatus.VERIFIED
            assert replay.verified_at == first_verified_at

    def test_exchange_works_only_after_verified(self) -> None:
        with make_session() as db:
            _, challenge, _ = create_customer_telegram_login_request(db)
            customer = seed_customer(db, telegram_user_id=123456)
            verify_customer_telegram_login_request(
                db, challenge, telegram_user_id=123456
            )
            _, _, session_token, _ = exchange_customer_telegram_login_request(db, challenge)
            assert session_token is not None
            assert len(session_token) > 0

    def test_first_exchange_succeeds(self) -> None:
        with make_session() as db:
            _, challenge, _ = create_customer_telegram_login_request(db)
            customer = seed_customer(db, telegram_user_id=333333)
            verify_customer_telegram_login_request(
                db, challenge, telegram_user_id=333333
            )
            c, session, token, expires = exchange_customer_telegram_login_request(db, challenge)
            assert c.telegram_user_id == 333333
            assert session.customer_id == c.id
            assert get_customer_session(db, token) is not None

    def test_second_exchange_fails(self) -> None:
        with make_session() as db:
            _, challenge, _ = create_customer_telegram_login_request(db)
            customer = seed_customer(db, telegram_user_id=444444)
            verify_customer_telegram_login_request(
                db, challenge, telegram_user_id=444444
            )
            exchange_customer_telegram_login_request(db, challenge)
            with pytest.raises(CustomerTelegramLoginRequestConflictError):
                exchange_customer_telegram_login_request(db, challenge)
            sessions = db.scalars(select(CustomerSession)).all()
            assert len(sessions) == 1

    def test_expired_verified_cannot_exchange(self) -> None:
        with make_session() as db:
            request = CustomerTelegramLoginRequest(
                challenge_hash=hash_customer_telegram_challenge("expired-verified"),
                status=CustomerTelegramLoginRequestStatus.VERIFIED,
                expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),
                verified_at=datetime.now(timezone.utc) - timedelta(minutes=2),
                verified_telegram_user_id=555555,
            )
            db.add(request)
            db.commit()
            with pytest.raises(CustomerTelegramLoginRequestExpiredError):
                exchange_customer_telegram_login_request(db, "expired-verified")

    def test_inactive_customer_denied(self) -> None:
        with make_session() as db:
            _, challenge, _ = create_customer_telegram_login_request(db)
            customer = seed_customer(db, telegram_user_id=666666, is_active=False)
            verify_customer_telegram_login_request(
                db, challenge, telegram_user_id=666666
            )
            with pytest.raises(CustomerTelegramLoginInactiveCustomerError):
                exchange_customer_telegram_login_request(db, challenge)
            db.rollback()
            persisted_request = db.scalar(
                select(CustomerTelegramLoginRequest).where(
                    CustomerTelegramLoginRequest.challenge_hash
                    == hash_customer_telegram_challenge(challenge)
                )
            )
            assert persisted_request is not None
            assert persisted_request.status == CustomerTelegramLoginRequestStatus.VERIFIED
            assert db.scalars(select(CustomerSession)).all() == []

    def test_exchange_creates_missing_customer_from_verified_identity(self) -> None:
        with make_session() as db:
            _, challenge, _ = create_customer_telegram_login_request(db)
            verify_customer_telegram_login_request(
                db,
                challenge,
                telegram_user_id=666777,
                telegram_username="new_customer",
            )

            customer, session, token, _ = exchange_customer_telegram_login_request(
                db, challenge
            )

            assert customer.telegram_user_id == 666777
            assert customer.telegram_username == "new_customer"
            assert session.customer_id == customer.id
            assert get_customer_session(db, token) is not None

    def test_challenge_for_customer_a_cannot_become_customer_b(self) -> None:
        with make_session() as db:
            _, challenge_a, _ = create_customer_telegram_login_request(db)
            customer_a = seed_customer(db, telegram_user_id=777001)
            customer_b = seed_customer(db, telegram_user_id=777002)
            verify_customer_telegram_login_request(
                db, challenge_a, telegram_user_id=777001
            )
            c, _, _, _ = exchange_customer_telegram_login_request(db, challenge_a)
            assert c.telegram_user_id == 777001
            assert c.telegram_user_id != 777002

    def test_two_customer_negative(self) -> None:
        with make_session() as db:
            _, challenge_a, _ = create_customer_telegram_login_request(db)
            _, challenge_b, _ = create_customer_telegram_login_request(db)
            customer_a = seed_customer(db, telegram_user_id=888001)
            customer_b = seed_customer(db, telegram_user_id=888002)
            verify_customer_telegram_login_request(
                db, challenge_a, telegram_user_id=888001
            )
            verify_customer_telegram_login_request(
                db, challenge_b, telegram_user_id=888002
            )
            c_a, _, _, _ = exchange_customer_telegram_login_request(db, challenge_a)
            c_b, _, _, _ = exchange_customer_telegram_login_request(db, challenge_b)
            assert c_a.telegram_user_id == 888001
            assert c_b.telegram_user_id == 888002
            assert c_a.id != c_b.id


class TestApiEndpoints:
    def test_request_returns_challenge_and_expires(self) -> None:
        with make_session() as db:
            client = make_client(db)
            try:
                response = client.post("/api/v1/customer/auth/telegram/request")
                assert response.status_code == 200
                data = response.json()["data"]
                assert "challenge" in data
                assert "start_parameter" in data
                assert "expires_at" in data
                assert len(data["challenge"]) > 20
                assert data["start_parameter"] == data["challenge"]
            finally:
                teardown()

    @pytest.mark.parametrize("identity_field", ["telegram_user_id", "customer_id"])
    def test_request_rejects_browser_supplied_identity(
        self, identity_field: str
    ) -> None:
        with make_session() as db:
            client = make_client(db)
            try:
                response = client.post(
                    "/api/v1/customer/auth/telegram/request",
                    json={identity_field: 123456},
                )
                assert response.status_code == 422
                assert db.scalars(select(CustomerTelegramLoginRequest)).all() == []
            finally:
                teardown()

    def test_browser_cannot_supply_telegram_user_id(self) -> None:
        with make_session() as db:
            client = make_client(db)
            try:
                response = client.post(
                    "/api/v1/customer/auth/telegram/exchange",
                    json={"challenge": "test-challenge", "telegram_user_id": 123456},
                )
                assert response.status_code == 422
            finally:
                teardown()

    def test_browser_cannot_supply_customer_id(self) -> None:
        with make_session() as db:
            client = make_client(db)
            try:
                response = client.post(
                    "/api/v1/customer/auth/telegram/exchange",
                    json={"challenge": "test-challenge", "customer_id": 1},
                )
                assert response.status_code == 422
            finally:
                teardown()

    def test_pending_exchange_via_api(self) -> None:
        with make_session() as db:
            client = make_client(db)
            try:
                request_resp = client.post("/api/v1/customer/auth/telegram/request")
                challenge = request_resp.json()["data"]["challenge"]
                exchange_resp = client.post(
                    "/api/v1/customer/auth/telegram/exchange",
                    json={"challenge": challenge},
                )
                assert exchange_resp.status_code == 409
            finally:
                teardown()

    def test_exchange_sets_cookie(self) -> None:
        with make_session() as db:
            client = make_client(db)
            try:
                request_resp = client.post("/api/v1/customer/auth/telegram/request")
                challenge = request_resp.json()["data"]["challenge"]
                seed_customer(db, telegram_user_id=999001)
                verify_customer_telegram_login_request(
                    db, challenge, telegram_user_id=999001
                )
                exchange_resp = client.post(
                    "/api/v1/customer/auth/telegram/exchange",
                    json={"challenge": challenge},
                )
                assert exchange_resp.status_code == 200
                cookie_header = exchange_resp.headers["set-cookie"]
                assert "viralinmas_customer_session=" in cookie_header
                assert "HttpOnly" in cookie_header
                assert "SameSite=lax" in cookie_header
                assert "Path=/" in cookie_header
            finally:
                teardown()

    @pytest.mark.parametrize(
        ("app_env", "expects_secure", "telegram_user_id"),
        [
            ("development", False, 999011),
            ("production", True, 999012),
        ],
    )
    def test_exchange_cookie_secure_follows_environment(
        self,
        monkeypatch: pytest.MonkeyPatch,
        app_env: str,
        expects_secure: bool,
        telegram_user_id: int,
    ) -> None:
        monkeypatch.setattr(settings, "app_env", app_env)
        with make_session() as db:
            client = make_client(db)
            try:
                request_resp = client.post("/api/v1/customer/auth/telegram/request")
                challenge = request_resp.json()["data"]["challenge"]
                seed_customer(db, telegram_user_id=telegram_user_id)
                verify_customer_telegram_login_request(
                    db, challenge, telegram_user_id=telegram_user_id
                )

                exchange_resp = client.post(
                    "/api/v1/customer/auth/telegram/exchange",
                    json={"challenge": challenge},
                )

                cookie_header = exchange_resp.headers["set-cookie"]
                assert ("Secure" in cookie_header) is expects_secure
            finally:
                teardown()

    def test_admin_cookie_cannot_exchange_pending_request(self) -> None:
        with make_session() as db:
            client = make_client(db)
            try:
                request_resp = client.post("/api/v1/customer/auth/telegram/request")
                challenge = request_resp.json()["data"]["challenge"]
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
                response = client.post(
                    "/api/v1/customer/auth/telegram/exchange",
                    json={"challenge": challenge},
                    cookies={"viralinmas_session": admin_token},
                )
                assert response.status_code == 409
                assert "viralinmas_customer_session=" not in response.headers.get(
                    "set-cookie", ""
                )
            finally:
                teardown()

    def test_exchange_response_no_token_hash(self) -> None:
        with make_session() as db:
            client = make_client(db)
            try:
                request_resp = client.post("/api/v1/customer/auth/telegram/request")
                challenge = request_resp.json()["data"]["challenge"]
                seed_customer(db, telegram_user_id=999003)
                verify_customer_telegram_login_request(
                    db, challenge, telegram_user_id=999003
                )
                exchange_resp = client.post(
                    "/api/v1/customer/auth/telegram/exchange",
                    json={"challenge": challenge},
                )
                data = exchange_resp.json()["data"]
                assert "token" not in data
                assert "token_hash" not in data
                assert "session_token" not in data
                assert "customer" in data
                assert "expires_at" in data
            finally:
                teardown()


class TestRequestEndpointSecurity:
    def test_no_public_trust_bypass(self) -> None:
        # ``app.routes`` is lazily wrapped by FastAPI, so the flattened OpenAPI
        # path map is the authoritative view of every mounted route.
        registered = set(app.openapi()["paths"])
        for path in registered:
            if "telegram" in path and path.rsplit("/", 1)[-1].startswith("verify"):
                pytest.fail(f"Public verification endpoint found: {path}")
        assert "/api/v1/internal/customer-auth/telegram/proofs" in registered

    def test_customer_session_does_not_authenticate_admin(self) -> None:
        with make_session() as db:
            client = make_client(db)
            try:
                customer = seed_customer(db, telegram_user_id=999010)
                _, customer_token, _ = create_customer_session(db, customer)
                response = client.get(
                    "/api/v1/auth/me",
                    cookies={"viralinmas_customer_session": customer_token},
                )
                assert response.status_code == 401
            finally:
                teardown()
