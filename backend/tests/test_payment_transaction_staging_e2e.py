from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from app.auth.password import hash_password
from app.models import AdminRole, AdminUser
from app.services import payment_transaction_decision_service as decision
from app.services import payment_transaction_worker_service as worker


def _tx():
    return SimpleNamespace(
        id=10, user_id=123, package_type="single", transaction_code="STG-10", status="pending"
    )


def _context():
    return decision.TransactionDecisionContext(
        transaction=_tx(),
        items=[SimpleNamespace(package_id=7)],
        packages=[SimpleNamespace(id=7, group_id=-1007, link=None)],
        approve_action=None,
        reject_action=None,
    )


def _request():
    from starlette.requests import Request

    return Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/api/v1/telegram-actions/9/transaction-recovery",
            "headers": [],
            "client": ("testclient", 50000),
        }
    )


OWNER_PASSWORD = "SyntheticOwnerReauth12345!"
OWNER_PASSWORD_HASH = hash_password(OWNER_PASSWORD)


def _owner():
    return AdminUser(
        id=1,
        username="owner",
        password_hash=OWNER_PASSWORD_HASH,
        role=AdminRole.OWNER,
        is_active=True,
    )


class FakeDb:
    def __init__(self):
        self.added = []
        self.commits = 0

    def add(self, row):
        self.added.append(row)

    def commit(self):
        self.commits += 1

    def rollback(self):
        return None

    def refresh(self, row):
        return None

    def get_bind(self):
        # Fresh re-auth skips PostgreSQL advisory locks on non-PG test doubles.
        return SimpleNamespace(dialect=SimpleNamespace(name="sqlite"))

    def scalar(self, *args, **kwargs):
        return None

    def execute(self, *args, **kwargs):
        return None


def _staging(monkeypatch, *, enabled=True):
    monkeypatch.setattr(decision.settings, "app_env", "staging")
    monkeypatch.setattr(decision.settings, "telegram_live_execution", True)
    monkeypatch.setattr(decision.settings, "telegram_transaction_staging_execution_enabled", enabled)
    monkeypatch.setattr(decision.settings, "telegram_transaction_staging_user_ids", "123")
    monkeypatch.setattr(decision.settings, "telegram_transaction_staging_chat_ids", "-1007")
    monkeypatch.setattr(decision.settings, "telegram_transaction_staging_package_ids", "7")
    monkeypatch.setattr(decision.settings, "telegram_transaction_staging_static_links", "")


def test_staging_settings_are_fail_closed_by_default():
    assert decision.settings.telegram_transaction_staging_execution_enabled is False
    assert decision.settings.telegram_transaction_staging_expected_bot_id == 0


def test_staging_validator_rejects_production_payload():
    action = SimpleNamespace(
        bot_key="payment", action_type="payment_transaction_approve",
        payload={"contract_version": 2, "worker_ready": True, "execution_enabled": True,
                 "environment": "production", "decision": "approve"},
    )
    with pytest.raises(worker.PaymentTransactionWorkerSafetyError):
        worker.validate_transaction_action(action, expected_environment="staging")


def test_production_validator_rejects_staging_payload():
    action = SimpleNamespace(
        bot_key="payment", action_type="payment_transaction_approve",
        payload={"contract_version": 2, "worker_ready": True, "execution_enabled": True,
                 "environment": "staging", "staging_target_validated": True, "decision": "approve"},
    )
    with pytest.raises(worker.PaymentTransactionWorkerSafetyError):
        worker.validate_transaction_action(action)


def test_staging_queue_requires_explicit_opt_in(monkeypatch):
    _staging(monkeypatch, enabled=False)
    monkeypatch.setattr(decision, "load_context", lambda *args, **kwargs: _context())
    with pytest.raises(decision.PaymentTransactionDecisionConflictError, match="opt-in"):
        decision.queue_transaction_decision(
            db=FakeDb(), owner=_owner(), transaction_id=10, decision="approve"
        )


def test_staging_queue_rejects_wrong_recipient(monkeypatch):
    _staging(monkeypatch)
    monkeypatch.setattr(decision.settings, "telegram_transaction_staging_user_ids", "999")
    monkeypatch.setattr(decision, "load_context", lambda *args, **kwargs: _context())
    with pytest.raises(decision.PaymentTransactionDecisionConflictError, match="allowlist"):
        decision.queue_transaction_decision(
            db=FakeDb(), owner=_owner(), transaction_id=10, decision="approve"
        )


def test_staging_queue_rejects_wrong_package(monkeypatch):
    _staging(monkeypatch)
    monkeypatch.setattr(decision.settings, "telegram_transaction_staging_package_ids", "8")
    monkeypatch.setattr(decision, "load_context", lambda *args, **kwargs: _context())
    with pytest.raises(decision.PaymentTransactionDecisionConflictError, match="allowlist"):
        decision.queue_transaction_decision(
            db=FakeDb(), owner=_owner(), transaction_id=10, decision="approve"
        )


def test_valid_staging_queue_has_explicit_environment(monkeypatch):
    _staging(monkeypatch)
    captured = {}
    action = SimpleNamespace(id=9, payload={}, action_type="payment_transaction_approve", user_id=123)
    monkeypatch.setattr(decision, "load_context", lambda *args, **kwargs: _context())
    monkeypatch.setattr(decision, "enqueue_telegram_action", lambda db, **kwargs: captured.update(kwargs) or action)
    db = FakeDb()
    decision.queue_transaction_decision(db=db, owner=_owner(), transaction_id=10, decision="approve")
    assert captured["payload"]["environment"] == "staging"
    assert captured["payload"]["execution_enabled"] is True
    assert captured["payload"]["staging_target_validated"] is True


def test_staging_queue_requires_global_live_gate(monkeypatch):
    _staging(monkeypatch)
    monkeypatch.setattr(decision.settings, "telegram_live_execution", False)
    monkeypatch.setattr(decision, "load_context", lambda *args, **kwargs: _context())
    with pytest.raises(decision.PaymentTransactionDecisionConflictError, match="live execution"):
        decision.queue_transaction_decision(
            db=FakeDb(), owner=_owner(), transaction_id=10, decision="approve"
        )


def test_staging_static_link_has_priority_over_allowed_group(monkeypatch):
    _staging(monkeypatch)
    context = decision.TransactionDecisionContext(
        transaction=_tx(),
        items=[SimpleNamespace(package_id=7)],
        packages=[SimpleNamespace(id=7, group_id=-1007, link="https://t.me/unallowed")],
        approve_action=None,
        reject_action=None,
    )
    monkeypatch.setattr(decision, "load_context", lambda *args, **kwargs: context)
    with pytest.raises(decision.PaymentTransactionDecisionConflictError, match="allowlist"):
        decision.queue_transaction_decision(
            db=FakeDb(), owner=_owner(), transaction_id=10, decision="approve"
        )


def test_staging_static_link_allowlist_is_used(monkeypatch):
    _staging(monkeypatch)
    monkeypatch.setattr(
        decision.settings,
        "telegram_transaction_staging_static_links",
        "https://t.me/allowed",
    )
    context = decision.TransactionDecisionContext(
        transaction=_tx(),
        items=[SimpleNamespace(package_id=7)],
        packages=[SimpleNamespace(id=7, group_id=-1007, link="https://t.me/allowed")],
        approve_action=None,
        reject_action=None,
    )
    monkeypatch.setattr(decision, "load_context", lambda *args, **kwargs: context)
    captured = {}
    monkeypatch.setattr(
        decision,
        "enqueue_telegram_action",
        lambda db, **kwargs: captured.update(kwargs) or SimpleNamespace(id=1, payload=kwargs["payload"]),
    )
    decision.queue_transaction_decision(
        db=FakeDb(), owner=_owner(), transaction_id=10, decision="approve"
    )
    assert captured["payload"]["staging_target_validated"] is True


def test_staging_personal_invite_requires_nonzero_allowed_group(monkeypatch):
    _staging(monkeypatch)
    context = decision.TransactionDecisionContext(
        transaction=_tx(),
        items=[SimpleNamespace(package_id=7)],
        packages=[SimpleNamespace(id=7, group_id=0, link=None)],
        approve_action=None,
        reject_action=None,
    )
    monkeypatch.setattr(decision, "load_context", lambda *args, **kwargs: context)
    with pytest.raises(decision.PaymentTransactionDecisionConflictError, match="static link atau group_id"):
        decision.queue_transaction_decision(
            db=FakeDb(), owner=_owner(), transaction_id=10, decision="approve"
        )


def test_staging_validator_requires_target_marker():
    action = SimpleNamespace(
        bot_key="payment", action_type="payment_transaction_approve",
        payload={"contract_version": 2, "worker_ready": True, "execution_enabled": True,
                 "environment": "staging", "decision": "approve"},
    )
    with pytest.raises(worker.PaymentTransactionWorkerSafetyError, match="Target staging"):
        worker.validate_transaction_action(action, expected_environment="staging")


def _valid_staging_action(decision_name="approve"):
    return SimpleNamespace(
        id=9,
        user_id=123,
        bot_key="payment",
        action_type=f"payment_transaction_{decision_name}",
        payload={
            "contract_version": 2,
            "transaction_id": 10,
            "transaction_code": "STG-10",
            "package_ids": [7],
            "worker_ready": True,
            "execution_enabled": True,
            "environment": "staging",
            "staging_target_validated": True,
            "decision": decision_name,
        },
    )


class _DispatcherDb:
    def __init__(self, action):
        self.action = action

    def get(self, model, action_id):
        return self.action


@pytest.mark.parametrize(
    ("decision_name", "child_name"),
    [
        ("approve", "execute_approval_action"),
        ("reject", "execute_rejection_action"),
    ],
)
def test_staging_dispatcher_propagates_expected_environment(
    monkeypatch, decision_name, child_name
):
    _staging(monkeypatch)
    captured = {}
    action = _valid_staging_action(decision_name)

    def fake_child(*args, **kwargs):
        captured.update(kwargs)
        return {"success": True}

    monkeypatch.setattr(worker, child_name, fake_child)
    result = worker.execute_transaction_decision_action(
        _DispatcherDb(action),
        action_id=9,
        worker_name="staging-test",
        client=SimpleNamespace(),
        expected_environment="staging",
    )

    assert result == {"success": True}
    assert captured["expected_environment"] == "staging"


def test_staging_execution_rejects_current_static_link_drift_before_mutation(monkeypatch):
    _staging(monkeypatch)
    monkeypatch.setattr(
        worker.settings,
        "telegram_transaction_staging_static_links",
        "https://t.me/allowed",
    )
    action = _valid_staging_action()
    bundle = worker.TransactionBundle(
        transaction=_tx(),
        items=[SimpleNamespace(package_id=7)],
        packages=[SimpleNamespace(id=7, group_id=-1007, link="https://t.me/drifted")],
    )
    monkeypatch.setattr(
        worker,
        "load_transaction_bundle",
        lambda *args, **kwargs: bundle,
    )

    class Client:
        def __init__(self):
            self.send_calls = 0
            self.create_calls = 0

        def send_message(self, **kwargs):
            self.send_calls += 1

        def create_chat_invite_link(self, **kwargs):
            self.create_calls += 1

    client = Client()
    with pytest.raises(worker.PaymentTransactionWorkerSafetyError, match="Static link"):
        worker.execute_approval_action(
            _DispatcherDb(action),
            action_id=9,
            worker_name="staging-test",
            client=client,
            expected_environment="staging",
        )
    assert client.send_calls == 0
    assert client.create_calls == 0


@pytest.mark.parametrize(
    ("setting_name", "value"),
    [
        ("telegram_live_execution", False),
        ("telegram_transaction_staging_execution_enabled", False),
    ],
)
def test_staging_validator_requires_current_execution_flags(monkeypatch, setting_name, value):
    _staging(monkeypatch)
    monkeypatch.setattr(worker.settings, setting_name, value)
    with pytest.raises(worker.PaymentTransactionWorkerSafetyError):
        worker.validate_transaction_action(
            _valid_staging_action(),
            expected_environment="staging",
        )


def test_staging_validator_accepts_valid_current_execution_flags(monkeypatch):
    _staging(monkeypatch)
    assert (
        worker.validate_transaction_action(
            _valid_staging_action(),
            expected_environment="staging",
        )
        == "approve"
    )


def _runtime_settings(monkeypatch):
    monkeypatch.setattr(worker.settings, "app_env", "staging")
    monkeypatch.setattr(
        worker.settings,
        "telegram_transaction_staging_db_name",
        "viralinmas_staging",
    )
    monkeypatch.setattr(
        worker.settings, "telegram_transaction_staging_db_host", "staging-db"
    )
    monkeypatch.setattr(
        worker.settings, "telegram_transaction_staging_db_port", 5432
    )
    monkeypatch.setattr(
        worker.settings,
        "telegram_transaction_staging_db_user",
        "staging-worker",
    )
    monkeypatch.setattr(worker.settings, "telegram_live_execution", True)
    monkeypatch.setattr(worker.settings, "telegram_transaction_staging_execution_enabled", True)
    monkeypatch.setattr(
        worker.settings,
        "telegram_payment_bot_token",
        SimpleNamespace(get_secret_value=lambda: "dummy-token"),
    )
    monkeypatch.setattr(worker.settings, "telegram_transaction_staging_expected_bot_id", 12345)


def _runtime_engine(database="viralinmas_staging", host="staging-db", port=5432, user="staging-worker"):
    return SimpleNamespace(
        url=SimpleNamespace(
            drivername="postgresql+psycopg",
            database=database,
            host=host,
            port=port,
            username=user,
        )
    )


@pytest.mark.parametrize(
    ("database", "host", "port", "user"),
    [
        ("", "staging-db", 5432, "staging-worker"),
        ("wrong-db", "staging-db", 5432, "staging-worker"),
        ("viralinmas_staging", "wrong-host", 5432, "staging-worker"),
        ("viralinmas_staging", "staging-db", 5433, "staging-worker"),
        ("viralinmas_staging", "staging-db", 5432, "wrong-user"),
    ],
)
def test_staging_runtime_rejects_wrong_database_identity(
    monkeypatch, database, host, port, user
):
    _runtime_settings(monkeypatch)
    monkeypatch.setattr(worker, "engine", _runtime_engine(database, host, port, user))
    with pytest.raises(worker.PaymentTransactionWorkerSafetyError):
        worker.verify_staging_transaction_worker_runtime()


def test_staging_runtime_accepts_exact_database_identity(monkeypatch):
    _runtime_settings(monkeypatch)
    monkeypatch.setattr(worker, "engine", _runtime_engine())
    worker.verify_staging_transaction_worker_runtime()


def test_staging_runtime_identity_is_independent_of_payment_import(monkeypatch):
    """Only the transaction staging identity may arm this worker.

    The engine matches the transaction staging identity while the
    payment-import staging settings deliberately point elsewhere. If the
    worker still consulted them, this would raise.
    """
    _runtime_settings(monkeypatch)
    monkeypatch.setattr(worker.settings, "payment_import_staging_database", "import-db")
    monkeypatch.setattr(worker.settings, "payment_import_staging_host", "import-host")
    monkeypatch.setattr(worker.settings, "payment_import_staging_port", 9999)
    monkeypatch.setattr(worker.settings, "payment_import_staging_user", "import-user")
    monkeypatch.setattr(worker, "engine", _runtime_engine())
    worker.verify_staging_transaction_worker_runtime()


def test_staging_cli_dry_run_never_verifies_claims_or_creates_client(monkeypatch, capsys):
    from scripts import telegram_transaction_worker_staging_e2e as cli

    def fail_if_called(*args, **kwargs):
        raise AssertionError("dry-run must not call staging runtime, client, or claim")

    monkeypatch.setattr(cli, "parse_args", lambda: SimpleNamespace(max_jobs=1, execute_staging=False))
    monkeypatch.setattr(cli, "verify_staging_transaction_worker_runtime", fail_if_called)
    monkeypatch.setattr(cli, "get_payment_telegram_client", fail_if_called)
    monkeypatch.setattr(cli, "claim_next_staging_transaction_action", fail_if_called)
    cli.main()
    assert "DRY-RUN" in capsys.readouterr().out


def test_staging_recovery_api_passes_staging_environment(monkeypatch):
    from app.api.v1 import telegram_actions
    from app.schemas.telegram_action import TelegramTransactionRecoveryRequest

    captured = {}
    monkeypatch.setattr(telegram_actions.settings, "app_env", "staging")

    def fake_recovery(*args, **kwargs):
        captured["expected_environment"] = kwargs["expected_environment"]
        return SimpleNamespace(
            id=9,
            action_type="payment_transaction_approve",
            bot_key="payment",
            user_id=123,
            chat_id=None,
            package_id=None,
            membership_action=None,
            status="planned",
            attempt_count=1,
            last_error=None,
            idempotency_key="recovery-9",
            payload={},
            result=None,
            created_by=1,
            created_at=datetime.now(timezone.utc),
            processed_at=None,
        )

    monkeypatch.setattr(telegram_actions, "recover_ambiguous_transaction_action", fake_recovery)
    monkeypatch.setattr(telegram_actions, "package_name_for_action", lambda *args: None)
    request = TelegramTransactionRecoveryRequest(
        confirmation="RECOVER",
        resolution="DELIVERED",
        reason="Owner confirmed",
        telegram_message_id=1,
        telegram_chat_id=123,
        owner_password=OWNER_PASSWORD,
    )
    telegram_actions.recover_transaction_action(
        action_id=9,
        payload=request,
        request=_request(),
        db=FakeDb(),
        owner=_owner(),
    )
    assert captured["expected_environment"] == "staging"


def test_production_recovery_api_keeps_production_environment(monkeypatch):
    from app.api.v1 import telegram_actions
    from app.schemas.telegram_action import TelegramTransactionRecoveryRequest

    captured = {}
    monkeypatch.setattr(telegram_actions.settings, "app_env", "production")

    def fake_recovery(*args, **kwargs):
        captured["expected_environment"] = kwargs["expected_environment"]
        return SimpleNamespace(
            id=9,
            action_type="payment_transaction_approve",
            bot_key="payment",
            user_id=123,
            chat_id=None,
            package_id=None,
            membership_action=None,
            status="planned",
            attempt_count=1,
            last_error=None,
            idempotency_key="recovery-9",
            payload={},
            result=None,
            created_by=1,
            created_at=datetime.now(timezone.utc),
            processed_at=None,
        )

    monkeypatch.setattr(telegram_actions, "recover_ambiguous_transaction_action", fake_recovery)
    monkeypatch.setattr(telegram_actions, "package_name_for_action", lambda *args: None)
    request = TelegramTransactionRecoveryRequest(
        confirmation="RECOVER",
        resolution="DELIVERED",
        reason="Owner confirmed",
        telegram_message_id=1,
        telegram_chat_id=123,
        owner_password=OWNER_PASSWORD,
    )
    telegram_actions.recover_transaction_action(
        action_id=9,
        payload=request,
        request=_request(),
        db=FakeDb(),
        owner=_owner(),
    )
    assert captured["expected_environment"] == "production"


def test_staging_cli_default_is_dry_run(monkeypatch, capsys):
    from scripts import telegram_transaction_worker_staging_e2e as cli

    monkeypatch.setattr(cli, "parse_args", lambda: SimpleNamespace(max_jobs=1, execute_staging=False))
    cli.main()
    output = capsys.readouterr().out
    assert "DRY-RUN" in output
    assert "Telegram request" in output


def test_personal_invite_failure_revokes_fake_link():
    from app.services.payment_personal_invite_service import provision_personal_invite
    from app.models import VipPackage

    class Db:
        def scalar(self, query): return None
        def add(self, row): pass
        def commit(self): raise RuntimeError("persistence failure")
        def rollback(self): pass

    class Client:
        def __init__(self): self.created = 0; self.revoked = 0
        def create_chat_invite_link(self, **kwargs): self.created += 1; return {"invite_link": "https://t.me/+fake"}
        def revoke_chat_invite_link(self, **kwargs): self.revoked += 1; return {}

    client = Client()
    with pytest.raises(RuntimeError):
        provision_personal_invite(Db(), client=client, user_id=123, package=VipPackage(id=7, group_id=-1007), created_by=1)
    assert client.created == 1
    assert client.revoked == 1
