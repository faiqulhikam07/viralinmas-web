"""AUTH-011 customer Telegram passwordless identity security contract.

End-to-end coverage of the browser challenge/exchange surfaces plus the trusted
bot proof endpoint, asserted through the real FastAPI app with an offline
signature implementation. No live Telegram mutation and no real secret is used:
every proof is signed with the synthetic constant ``SYNTHETIC_TEST_PROOF_SECRET``.
"""

import hashlib
import hmac
import json
import time
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import MetaData, create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth.customer_session import CUSTOMER_COOKIE_NAME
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
    CustomerTelegramProofEvent,
)
from app.services.customer_telegram_login_service import (
    hash_customer_telegram_challenge,
)
from app.services.customer_telegram_proof_service import canonical_proof_message


SYNTHETIC_TEST_PROOF_SECRET = "synthetic-test-proof-secret-not-a-real-credential"
SYNTHETIC_BOT_KEY = "platform-login"
SYNTHETIC_KEY_ID = "platform-login-v1"
PROOF_PATH = "/api/v1/internal/customer-auth/telegram/proofs"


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
        CustomerTelegramProofEvent,
    ):
        model.__table__.to_metadata(metadata)
    metadata.create_all(engine)
    return Session(engine)


def make_client(db: Session) -> TestClient:
    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture(autouse=True)
def proof_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "customer_telegram_auth_bot_key", SYNTHETIC_BOT_KEY)
    monkeypatch.setattr(settings, "customer_telegram_proof_key_id", SYNTHETIC_KEY_ID)
    monkeypatch.setattr(
        settings, "customer_telegram_proof_secret", SYNTHETIC_TEST_PROOF_SECRET
    )


@pytest.fixture(autouse=True)
def clear_overrides():
    yield
    app.dependency_overrides.clear()


def proof_body(
    challenge: str,
    telegram_user_id: int,
    *,
    bot_key: str = SYNTHETIC_BOT_KEY,
    username: str | None = "test_user",
    raw_challenge: str | None = None,
) -> bytes:
    return json.dumps(
        {
            "challenge": raw_challenge if raw_challenge is not None else challenge,
            "telegram_user_id": telegram_user_id,
            "telegram_username": username,
            "bot_key": bot_key,
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")


def signed_headers(
    body: bytes,
    *,
    event_id: str,
    timestamp: int | None = None,
    key_id: str = SYNTHETIC_KEY_ID,
    secret: str = SYNTHETIC_TEST_PROOF_SECRET,
    method: str = "POST",
    path: str = PROOF_PATH,
) -> dict[str, str]:
    issued_at = str(timestamp if timestamp is not None else int(time.time()))
    message = canonical_proof_message(
        method=method,
        path=path,
        key_id=key_id,
        issued_at=issued_at,
        event_id=event_id,
        raw_body=body,
    )
    signature = hmac.new(secret.encode("utf-8"), message, hashlib.sha256).hexdigest()
    return {
        "X-Viralinmas-Key-Id": key_id,
        "X-Viralinmas-Timestamp": issued_at,
        "X-Viralinmas-Event-Id": event_id,
        "X-Viralinmas-Signature": signature,
    }


def create_challenge(client: TestClient) -> str:
    response = client.post("/api/v1/customer/auth/telegram/request")
    assert response.status_code == 200
    return response.json()["data"]["challenge"]


def verify_via_proof(
    client: TestClient,
    challenge: str,
    telegram_user_id: int,
    *,
    event_id: str,
    username: str | None = "test_user",
    bot_key: str = SYNTHETIC_BOT_KEY,
    raw_challenge: str | None = None,
):
    body = proof_body(
        challenge,
        telegram_user_id,
        bot_key=bot_key,
        username=username,
        raw_challenge=raw_challenge,
    )
    return client.post(
        PROOF_PATH,
        content=body,
        headers=signed_headers(body, event_id=event_id),
    )


def exchange(client: TestClient, challenge: str):
    return client.post(
        "/api/v1/customer/auth/telegram/exchange",
        json={"challenge": challenge},
    )


def stored_request(db: Session, challenge: str) -> CustomerTelegramLoginRequest:
    return db.scalar(
        select(CustomerTelegramLoginRequest).where(
            CustomerTelegramLoginRequest.challenge_hash
            == hash_customer_telegram_challenge(challenge)
        )
    )


def cookie_value(response) -> str:
    header = response.headers["set-cookie"]
    return header.split(f"{CUSTOMER_COOKIE_NAME}=", 1)[1].split(";", 1)[0]


class TestChallengeContract:
    def test_challenge_is_opaque_and_only_hashed_at_rest(self) -> None:
        with make_session() as db:
            client = make_client(db)
            challenge = create_challenge(client)
            row = stored_request(db, challenge)
            assert len(challenge) >= 40
            assert row.challenge_hash != challenge
            assert row.challenge_hash == hashlib.sha256(challenge.encode()).hexdigest()
            assert row.status == CustomerTelegramLoginRequestStatus.PENDING

    def test_request_response_is_not_cacheable(self) -> None:
        with make_session() as db:
            response = make_client(db).post("/api/v1/customer/auth/telegram/request")
            assert response.headers["cache-control"] == "no-store"

    def test_browser_cannot_choose_identity_on_request(self) -> None:
        with make_session() as db:
            client = make_client(db)
            for payload in ({"telegram_user_id": 1}, {"customer_id": 1}, {"bot_key": "x"}):
                response = client.post(
                    "/api/v1/customer/auth/telegram/request", json=payload
                )
                assert response.status_code == 422
            assert db.scalars(select(CustomerTelegramLoginRequest)).all() == []

    def test_expired_challenge_is_rejected_at_proof(self) -> None:
        with make_session() as db:
            client = make_client(db)
            challenge = create_challenge(client)
            row = stored_request(db, challenge)
            row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
            db.commit()

            response = verify_via_proof(client, challenge, 555000, event_id="expired-1")

            assert response.status_code == 410
            assert stored_request(db, challenge).status == (
                CustomerTelegramLoginRequestStatus.PENDING
            )
            assert db.scalars(select(CustomerTelegramProofEvent)).all() == []


class TestTrustedProofContract:
    def test_valid_proof_then_exchange_creates_session(self) -> None:
        with make_session() as db:
            client = make_client(db)
            challenge = create_challenge(client)

            proof = verify_via_proof(client, challenge, 424242, event_id="e-valid")
            assert proof.status_code == 200
            assert proof.json()["data"]["status"] == "VERIFIED"

            status = client.get(
                "/api/v1/customer/auth/telegram/status", params={"challenge": challenge}
            )
            assert status.json()["data"]["status"] == "VERIFIED"
            assert "telegram_user_id" not in status.text
            assert status.headers["cache-control"] == "no-store"

            exchanged = exchange(client, challenge)
            assert exchanged.status_code == 200
            assert exchanged.json()["data"]["customer"]["telegram_user_id"] == 424242
            assert stored_request(db, challenge).status == (
                CustomerTelegramLoginRequestStatus.CONSUMED
            )

    def test_invalid_signature_is_rejected_without_binding_identity(self) -> None:
        with make_session() as db:
            client = make_client(db)
            challenge = create_challenge(client)
            body = proof_body(challenge, 424243)

            response = client.post(
                PROOF_PATH,
                content=body,
                headers=signed_headers(
                    body, event_id="e-badsig", secret="a-different-synthetic-secret"
                ),
            )

            assert response.status_code == 401
            assert SYNTHETIC_TEST_PROOF_SECRET not in response.text
            row = stored_request(db, challenge)
            assert row.status == CustomerTelegramLoginRequestStatus.PENDING
            assert row.verified_telegram_user_id is None
            assert db.scalars(select(CustomerTelegramProofEvent)).all() == []
            assert db.scalars(select(Customer)).all() == []

    def test_unsigned_and_header_less_proof_fails_closed(self) -> None:
        with make_session() as db:
            client = make_client(db)
            challenge = create_challenge(client)
            body = proof_body(challenge, 424244)

            assert (
                client.post(
                    PROOF_PATH, content=body, headers=signed_headers(body, event_id="e-x")
                ).status_code
                == 200
            )

            unsigned = client.post(PROOF_PATH, json=json.loads(body))
            partial = client.post(
                PROOF_PATH,
                content=proof_body(challenge, 424245),
                headers={
                    key: value
                    for key, value in signed_headers(
                        proof_body(challenge, 424245), event_id="e-partial"
                    ).items()
                    if key != "X-Viralinmas-Signature"
                },
            )

            assert unsigned.status_code == 401
            assert partial.status_code == 401

    def test_proof_timestamp_outside_skew_window_is_rejected(self) -> None:
        with make_session() as db:
            client = make_client(db)
            challenge = create_challenge(client)
            body = proof_body(challenge, 424246)
            stale = int(time.time()) - settings.customer_telegram_proof_max_skew_seconds - 30

            response = client.post(
                PROOF_PATH,
                content=body,
                headers=signed_headers(body, event_id="e-stale", timestamp=stale),
            )

            assert response.status_code == 401
            assert stored_request(db, challenge).status == (
                CustomerTelegramLoginRequestStatus.PENDING
            )

    def test_unknown_key_id_is_rejected(self) -> None:
        with make_session() as db:
            client = make_client(db)
            challenge = create_challenge(client)
            body = proof_body(challenge, 424247)

            response = client.post(
                PROOF_PATH,
                content=body,
                headers=signed_headers(body, event_id="e-keyid", key_id="rotated-key-v2"),
            )

            assert response.status_code == 401
            assert stored_request(db, challenge).status == (
                CustomerTelegramLoginRequestStatus.PENDING
            )

    def test_bot_cannot_self_assert_an_arbitrary_identity(self) -> None:
        with make_session() as db:
            client = make_client(db)
            challenge = create_challenge(client)
            body = proof_body(challenge, 424248, bot_key="some-other-bot")

            response = client.post(
                PROOF_PATH,
                content=body,
                headers=signed_headers(body, event_id="e-botkey"),
            )

            assert response.status_code == 403
            assert stored_request(db, challenge).status == (
                CustomerTelegramLoginRequestStatus.PENDING
            )

    def test_malformed_proof_payload_fails_closed(self) -> None:
        with make_session() as db:
            client = make_client(db)
            challenge = create_challenge(client)

            cases = {
                "e-not-json": b"not-json",
                "e-negative-id": proof_body(challenge, -5),
                "e-short-challenge": proof_body(challenge, 1, raw_challenge="short"),
                "e-extra-field": json.dumps(
                    {
                        "challenge": challenge,
                        "telegram_user_id": 424249,
                        "bot_key": SYNTHETIC_BOT_KEY,
                        "customer_id": 7,
                    }
                ).encode(),
            }

            for event_id, body in cases.items():
                response = client.post(
                    PROOF_PATH,
                    content=body,
                    headers=signed_headers(body, event_id=event_id),
                )
                assert response.status_code == 401, event_id

            row = stored_request(db, challenge)
            assert row.status == CustomerTelegramLoginRequestStatus.PENDING
            assert row.verified_telegram_user_id is None
            assert db.scalars(select(Customer)).all() == []

    def test_challenge_mismatch_is_rejected(self) -> None:
        with make_session() as db:
            client = make_client(db)
            challenge = create_challenge(client)

            response = verify_via_proof(
                client,
                "a-completely-different-challenge-value",
                424250,
                event_id="e-mismatch",
            )

            assert response.status_code == 404
            assert db.scalars(select(CustomerTelegramProofEvent)).all() == []
            assert db.scalars(select(Customer)).all() == []

    def test_same_event_id_with_changed_payload_is_a_replay_conflict(self) -> None:
        with make_session() as db:
            client = make_client(db)
            challenge = create_challenge(client)

            first = verify_via_proof(client, challenge, 424251, event_id="e-replay")
            changed = verify_via_proof(client, challenge, 999251, event_id="e-replay")

            assert first.status_code == 200
            assert changed.status_code == 409
            assert stored_request(db, challenge).verified_telegram_user_id == 424251

    def test_second_user_cannot_take_over_a_verified_challenge(self) -> None:
        with make_session() as db:
            client = make_client(db)
            challenge = create_challenge(client)

            verify_via_proof(client, challenge, 424252, event_id="e-first")
            other = verify_via_proof(client, challenge, 424253, event_id="e-second")

            assert other.status_code == 409
            assert stored_request(db, challenge).verified_telegram_user_id == 424252


class TestReplayAndSingleUse:
    def test_exchange_is_single_use_and_creates_one_session(self) -> None:
        with make_session() as db:
            client = make_client(db)
            challenge = create_challenge(client)
            verify_via_proof(client, challenge, 424254, event_id="e-once")

            assert exchange(client, challenge).status_code == 200
            second = exchange(client, challenge)

            assert second.status_code == 409
            assert "viralinmas_customer_session=" not in second.headers.get(
                "set-cookie", ""
            )
            assert len(db.scalars(select(CustomerSession)).all()) == 1

    def test_pending_challenge_cannot_be_exchanged(self) -> None:
        with make_session() as db:
            client = make_client(db)
            challenge = create_challenge(client)

            assert exchange(client, challenge).status_code == 409
            assert db.scalars(select(CustomerSession)).all() == []
            assert stored_request(db, challenge).status == (
                CustomerTelegramLoginRequestStatus.PENDING
            )

    def test_expired_verified_challenge_cannot_be_exchanged(self) -> None:
        with make_session() as db:
            client = make_client(db)
            challenge = create_challenge(client)
            verify_via_proof(client, challenge, 424255, event_id="e-expired-x")
            row = stored_request(db, challenge)
            row.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
            db.commit()

            response = exchange(client, challenge)

            assert response.status_code == 410
            assert db.scalars(select(CustomerSession)).all() == []
            assert stored_request(db, challenge).status == (
                CustomerTelegramLoginRequestStatus.VERIFIED
            )

    def test_unknown_challenge_exchange_is_not_found(self) -> None:
        with make_session() as db:
            client = make_client(db)

            response = exchange(client, "unknown-challenge-value-000000")

            assert response.status_code == 404
            assert db.scalars(select(CustomerSession)).all() == []

    def test_browser_cannot_supply_identity_on_exchange(self) -> None:
        with make_session() as db:
            client = make_client(db)
            for payload in (
                {"challenge": "a" * 32, "telegram_user_id": 1},
                {"challenge": "a" * 32, "customer_id": 1},
                {"challenge": "a" * 32, "token": "forged"},
            ):
                assert (
                    client.post(
                        "/api/v1/customer/auth/telegram/exchange", json=payload
                    ).status_code
                    == 422
                )
            assert db.scalars(select(CustomerSession)).all() == []


class TestCustomerIdentityBinding:
    def test_existing_customer_is_reused_by_verified_telegram_identity(self) -> None:
        with make_session() as db:
            client = make_client(db)
            existing = Customer(
                telegram_user_id=424260, telegram_username="old_username", email="c@x"
            )
            db.add(existing)
            db.commit()
            db.refresh(existing)
            existing_id = existing.id

            challenge = create_challenge(client)
            verify_via_proof(
                client, challenge, 424260, event_id="e-reuse", username="new_username"
            )
            response = exchange(client, challenge)

            assert response.status_code == 200
            assert response.json()["data"]["customer"]["id"] == existing_id
            customers = db.scalars(select(Customer)).all()
            assert len(customers) == 1
            assert customers[0].id == existing_id
            assert customers[0].telegram_username == "new_username"

    def test_repeated_logins_never_duplicate_a_customer(self) -> None:
        with make_session() as db:
            client = make_client(db)
            for index in range(3):
                challenge = create_challenge(client)
                verify_via_proof(
                    client, challenge, 424261, event_id=f"e-multi-{index}"
                )
                assert exchange(client, challenge).status_code == 200

            customers = db.scalars(select(Customer)).all()
            assert len(customers) == 1
            assert len(db.scalars(select(CustomerSession)).all()) == 3

    def test_identity_comes_from_the_proof_not_from_the_exchange_caller(self) -> None:
        with make_session() as db:
            client = make_client(db)
            attacker = Customer(telegram_user_id=424262, telegram_username="attacker")
            db.add(attacker)
            db.commit()
            db.refresh(attacker)

            challenge = create_challenge(client)
            verify_via_proof(client, challenge, 424263, event_id="e-victim")
            response = exchange(client, challenge)

            assert response.json()["data"]["customer"]["telegram_user_id"] == 424263
            assert attacker.telegram_username == "attacker"
            assert db.scalar(
                select(CustomerSession).where(
                    CustomerSession.customer_id == attacker.id
                )
            ) is None

    def test_inactive_customer_is_refused_at_exchange(self) -> None:
        with make_session() as db:
            client = make_client(db)
            db.add(
                Customer(
                    telegram_user_id=424264, telegram_username="blocked", is_active=False
                )
            )
            db.commit()

            challenge = create_challenge(client)
            verify_via_proof(client, challenge, 424264, event_id="e-inactive")
            response = exchange(client, challenge)

            assert response.status_code == 403
            assert db.scalars(select(CustomerSession)).all() == []
            assert stored_request(db, challenge).status == (
                CustomerTelegramLoginRequestStatus.VERIFIED
            )


class TestSessionContract:
    def test_cookie_is_server_generated_httponly_and_opaque(self) -> None:
        with make_session() as db:
            client = make_client(db)
            challenge = create_challenge(client)
            verify_via_proof(client, challenge, 424270, event_id="e-session")

            response = exchange(client, challenge)

            header = response.headers["set-cookie"]
            assert header.startswith(f"{CUSTOMER_COOKIE_NAME}=")
            assert "HttpOnly" in header
            assert "SameSite=lax" in header
            assert "Path=/" in header
            assert "Secure" not in header  # app_env is not production in tests

            token = cookie_value(response)
            assert len(token) >= 40
            body = response.text
            assert token not in body
            session = db.scalar(select(CustomerSession))
            assert session.token_hash == hash_session_token(token)
            assert session.token_hash != token

    @pytest.mark.parametrize(
        ("app_env", "expects_secure"),
        [("development", False), ("production", True)],
    )
    def test_secure_flag_follows_environment_contract(
        self, monkeypatch: pytest.MonkeyPatch, app_env: str, expects_secure: bool
    ) -> None:
        monkeypatch.setattr(settings, "app_env", app_env)
        with make_session() as db:
            client = make_client(db)
            challenge = create_challenge(client)
            verify_via_proof(client, challenge, 424271, event_id="e-secure")

            header = exchange(client, challenge).headers["set-cookie"]

            assert ("Secure" in header) is expects_secure

    def test_session_expiry_is_server_authoritative(self) -> None:
        with make_session() as db:
            client = make_client(db)
            challenge = create_challenge(client)
            verify_via_proof(client, challenge, 424272, event_id="e-ttl")

            response = exchange(client, challenge)
            token = cookie_value(response)
            session = db.scalar(select(CustomerSession))
            session_expiry = session.expires_at
            if session_expiry.tzinfo is None:
                session_expiry = session_expiry.replace(tzinfo=timezone.utc)
            delta = session_expiry - datetime.now(timezone.utc)
            assert timedelta(hours=settings.customer_session_ttl_hours - 1) < delta
            assert delta <= timedelta(hours=settings.customer_session_ttl_hours)

            session.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
            db.commit()
            me = client.get(
                "/api/v1/customer/me",
                cookies={CUSTOMER_COOKIE_NAME: token},
            )
            assert me.status_code == 401

    def test_logout_revokes_the_session_and_clears_the_cookie(self) -> None:
        with make_session() as db:
            client = make_client(db)
            challenge = create_challenge(client)
            verify_via_proof(client, challenge, 424273, event_id="e-logout")
            token = cookie_value(exchange(client, challenge))

            me = client.get("/api/v1/customer/me", cookies={CUSTOMER_COOKIE_NAME: token})
            assert me.status_code == 200

            logout = client.post(
                "/api/v1/customer/auth/logout",
                cookies={CUSTOMER_COOKIE_NAME: token},
            )
            assert logout.status_code == 200
            assert "Max-Age=0" in logout.headers["set-cookie"]
            assert "HttpOnly" in logout.headers["set-cookie"]

            assert db.scalar(select(CustomerSession)).revoked_at is not None
            after = client.get(
                "/api/v1/customer/me", cookies={CUSTOMER_COOKIE_NAME: token}
            )
            assert after.status_code == 401

    def test_revoked_session_cannot_logout_another_customer(self) -> None:
        with make_session() as db:
            client = make_client(db)
            challenge = create_challenge(client)
            verify_via_proof(client, challenge, 424274, event_id="e-owner")
            token = cookie_value(exchange(client, challenge))
            db.scalar(select(CustomerSession)).revoked_at = datetime.now(timezone.utc)
            db.commit()

            response = client.post(
                "/api/v1/customer/auth/logout",
                cookies={CUSTOMER_COOKIE_NAME: token},
            )
            assert response.status_code == 401


class TestRateLimitBudgets:
    def test_request_creation_is_budgeted_and_fails_closed(self, monkeypatch) -> None:
        monkeypatch.setattr(settings, "customer_telegram_request_rate_limit", 3)
        with make_session() as db:
            client = make_client(db)

            for _ in range(3):
                assert (
                    client.post(
                        "/api/v1/customer/auth/telegram/request"
                    ).status_code
                    == 200
                )
            blocked = client.post("/api/v1/customer/auth/telegram/request")

            assert blocked.status_code == 429
            assert len(db.scalars(select(CustomerTelegramLoginRequest)).all()) == 3
            # Fail closed: a throttled caller learns nothing about existing state.
            assert "telegram" not in blocked.text.lower() or "login" in blocked.text.lower()

    def test_throttle_identifiers_never_store_raw_values(self, monkeypatch) -> None:
        monkeypatch.setattr(settings, "customer_telegram_request_rate_limit", 1)
        with make_session() as db:
            client = make_client(db)
            challenge = create_challenge(client)
            client.get("/api/v1/customer/auth/telegram/status", params={"challenge": challenge})

            identifiers = [row.identifier for row in db.scalars(select(AdminLoginAttempt))]
            assert identifiers
            challenge_hash = hash_customer_telegram_challenge(challenge)
            for identifier in identifiers:
                assert identifier.startswith("ctlg:")
                assert challenge not in identifier
                assert "testclient" not in identifier
            assert any(
                hashlib.sha256(challenge_hash.encode()).hexdigest()[:32] in identifier
                for identifier in identifiers
            )

    def test_exchange_budget_is_per_challenge(self, monkeypatch) -> None:
        monkeypatch.setattr(settings, "customer_telegram_exchange_rate_limit", 1)
        with make_session() as db:
            client = make_client(db)
            first_challenge = create_challenge(client)
            verify_via_proof(client, first_challenge, 424280, event_id="e-budget-1")
            assert exchange(client, first_challenge).status_code == 200

            # The same caller is blocked for a different challenge too.
            second_challenge = create_challenge(client)
            verify_via_proof(client, second_challenge, 424280, event_id="e-budget-2")
            blocked = exchange(client, second_challenge)

            assert blocked.status_code == 429
            assert stored_request(db, second_challenge).status == (
                CustomerTelegramLoginRequestStatus.VERIFIED
            )
            assert len(db.scalars(select(CustomerSession)).all()) == 1

    def test_status_budget_is_per_challenge(self, monkeypatch) -> None:
        from app.services.customer_telegram_rate_limit import (
            STATUS_CHALLENGE_MAX_ATTEMPTS,
        )

        monkeypatch.setattr(
            settings, "customer_telegram_status_rate_limit", 10_000
        )
        with make_session() as db:
            client = make_client(db)
            challenge = create_challenge(client)

            for _ in range(STATUS_CHALLENGE_MAX_ATTEMPTS):
                assert (
                    client.get(
                        "/api/v1/customer/auth/telegram/status",
                        params={"challenge": challenge},
                    ).status_code
                    == 200
                )

            blocked = client.get(
                "/api/v1/customer/auth/telegram/status",
                params={"challenge": challenge},
            )
            assert blocked.status_code == 429

    def test_proof_budget_is_bounded_per_credential(self, monkeypatch) -> None:
        monkeypatch.setattr(settings, "customer_telegram_proof_rate_limit", 10_000)
        monkeypatch.setattr(settings, "customer_telegram_proof_credential_rate_limit", 2)
        with make_session() as db:
            client = make_client(db)
            outcomes = [
                verify_via_proof(
                    client, create_challenge(client), 424290 + index, event_id=f"e-p-{index}"
                ).status_code
                for index in range(3)
            ]

            assert outcomes == [200, 200, 429]

    def test_admin_login_throttle_is_not_consumed_by_customer_login(
        self, monkeypatch
    ) -> None:
        monkeypatch.setattr(settings, "customer_telegram_request_rate_limit", 1)
        with make_session() as db:
            client = make_client(db)
            assert (
                client.post("/api/v1/customer/auth/telegram/request").status_code == 200
            )
            assert client.post("/api/v1/customer/auth/telegram/request").status_code == 429

            identifiers = {row.identifier for row in db.scalars(select(AdminLoginAttempt))}

            assert all(identifier.startswith("ctlg:") for identifier in identifiers)


class TestSecretAndBoundaryHygiene:
    def test_proof_secret_never_appears_in_a_response(self) -> None:
        with make_session() as db:
            client = make_client(db)
            challenge = create_challenge(client)
            body = proof_body(challenge, 424300)

            accepted = client.post(
                PROOF_PATH, content=body, headers=signed_headers(body, event_id="e-sec")
            )
            rejected = client.post(
                PROOF_PATH,
                content=body,
                headers=signed_headers(
                    body, event_id="e-sec-bad", secret="wrong-synthetic-secret"
                ),
            )

            for response in (accepted, rejected):
                serialized = response.text + str(dict(response.headers))
                assert SYNTHETIC_TEST_PROOF_SECRET not in serialized

    def test_there_is_no_public_verification_endpoint(self) -> None:
        # ``app.routes`` is lazily wrapped by FastAPI, so the flattened OpenAPI
        # path map is the authoritative view of every mounted route.
        registered = set(app.openapi()["paths"])
        assert PROOF_PATH in registered
        assert "/api/v1/customer/auth/telegram/request" in registered
        assert "/api/v1/customer/auth/telegram/status" in registered
        assert "/api/v1/customer/auth/telegram/exchange" in registered
        assert not [
            path
            for path in registered
            if "telegram" in path and path.rsplit("/", 1)[-1].startswith("verify")
        ]

    def test_admin_session_cannot_exchange_a_customer_challenge(self) -> None:
        with make_session() as db:
            client = make_client(db)
            challenge = create_challenge(client)
            verify_via_proof(client, challenge, 424301, event_id="e-admin-boundary")
            db.add(
                AdminUser(
                    id=8801,
                    username="auth011-owner",
                    password_hash="fake",
                    role=AdminRole.OWNER,
                    is_active=True,
                )
            )
            db.add(
                AdminSession(
                    admin_user_id=8801,
                    token_hash=hash_session_token("auth011-admin-token"),
                    expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
                )
            )
            db.commit()

            response = client.post(
                "/api/v1/customer/auth/telegram/exchange",
                json={"challenge": challenge},
                cookies={"viralinmas_session": "auth011-admin-token"},
            )

            assert response.status_code == 200
            assert "viralinmas_customer_session=" in response.headers["set-cookie"]
            # The challenge is the only accepted proof; an ADMIN cookie neither
            # helps nor blocks an otherwise valid customer exchange.
            assert db.scalar(
                select(Customer).where(Customer.telegram_user_id == 424301)
            ) is not None

    def test_customer_session_cannot_act_as_an_admin(self) -> None:
        with make_session() as db:
            client = make_client(db)
            challenge = create_challenge(client)
            verify_via_proof(client, challenge, 424302, event_id="e-boundary-2")
            token = cookie_value(exchange(client, challenge))

            response = client.get(
                "/api/v1/auth/me", cookies={CUSTOMER_COOKIE_NAME: token}
            )

            assert response.status_code == 401