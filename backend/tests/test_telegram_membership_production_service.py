from types import SimpleNamespace

import pytest

from app.services import (
    telegram_membership_production_service
    as service,
)
from app.services.telegram_executor import (
    TelegramExecutionError,
    TelegramExecutionResult,
)


def set_runtime(
    monkeypatch,
    *,
    database="viralinmas_prod",
    app_env="production",
    live=True,
    membership=True,
    token=object(),
    expected_bot_id=123456,
    configured_database="viralinmas_prod",
):
    monkeypatch.setattr(
        service,
        "engine",
        SimpleNamespace(
            url=SimpleNamespace(
                database=database,
                drivername=(
                    "postgresql+psycopg"
                ),
            )
        ),
    )

    monkeypatch.setattr(
        service,
        "settings",
        SimpleNamespace(
            app_env=app_env,
            payment_import_production_database=(
                configured_database
            ),
            telegram_live_execution=live,
            telegram_membership_execution_enabled=(
                membership
            ),
            telegram_payment_bot_token=token,
            telegram_payment_expected_bot_id=(
                expected_bot_id
            ),
        ),
    )


def make_action(
    *,
    action_type="membership_revoke",
    membership_action="revoke",
    environment="production",
    execution_enabled=True,
):
    return SimpleNamespace(
        bot_key="payment",
        user_id=123456,
        chat_id=-100987654,
        package_id=2,
        action_type=action_type,
        membership_action=membership_action,
        payload={
            "environment": environment,
            "execution_enabled": (
                execution_enabled
            ),
        },
    )


def test_runtime_blocks_non_production(
    monkeypatch,
):
    set_runtime(
        monkeypatch,
        app_env="staging",
    )

    with pytest.raises(
        service
        .ProductionMembershipWorkerSafetyError
    ):
        service.verify_production_worker_runtime()


def test_runtime_requires_exact_database(
    monkeypatch,
):
    set_runtime(
        monkeypatch,
        database="wrong_prod",
    )

    with pytest.raises(
        service
        .ProductionMembershipWorkerSafetyError
    ):
        service.verify_production_worker_runtime()


def test_runtime_requires_live_gate(
    monkeypatch,
):
    set_runtime(
        monkeypatch,
        live=False,
    )

    with pytest.raises(
        service
        .ProductionMembershipWorkerSafetyError
    ):
        service.verify_production_worker_runtime()


def test_runtime_requires_membership_gate(
    monkeypatch,
):
    set_runtime(
        monkeypatch,
        membership=False,
    )

    with pytest.raises(
        service
        .ProductionMembershipWorkerSafetyError
    ):
        service.verify_production_worker_runtime()


def test_runtime_requires_token(
    monkeypatch,
):
    set_runtime(
        monkeypatch,
        token=None,
    )

    with pytest.raises(
        service
        .ProductionMembershipWorkerSafetyError
    ):
        service.verify_production_worker_runtime()


def test_runtime_requires_expected_bot_id(
    monkeypatch,
):
    set_runtime(
        monkeypatch,
        expected_bot_id=0,
    )

    with pytest.raises(
        service
        .ProductionMembershipWorkerSafetyError
    ):
        service.verify_production_worker_runtime()


def test_runtime_passes_all_gates(
    monkeypatch,
):
    set_runtime(
        monkeypatch,
    )

    service.verify_production_worker_runtime()


def test_action_rejects_development():
    action = make_action(
        environment="development",
    )

    with pytest.raises(
        TelegramExecutionError
    ):
        service.validate_production_membership_action(
            action
        )


def test_action_rejects_execution_disabled():
    action = make_action(
        execution_enabled=False,
    )

    with pytest.raises(
        TelegramExecutionError
    ):
        service.validate_production_membership_action(
            action
        )


class FakeExecutor:
    def __init__(self):
        self.calls = []

    def revoke_membership(
        self,
        **kwargs,
    ):
        self.calls.append(
            ("revoke", kwargs)
        )

        return TelegramExecutionResult(
            success=True,
            operation="ban_chat_member",
            execution_mode="test",
            telegram_api_called=False,
            message="ok",
            details={},
        )

    def restore_membership(
        self,
        **kwargs,
    ):
        self.calls.append(
            ("restore", kwargs)
        )

        return TelegramExecutionResult(
            success=True,
            operation="unban_chat_member",
            execution_mode="test",
            telegram_api_called=False,
            message="ok",
            details={},
        )


def test_execute_revoke_uses_executor():
    action = make_action()
    executor = FakeExecutor()

    result = (
        service
        .execute_production_membership_action(
            action=action,
            executor=executor,
        )
    )

    assert result.success is True
    assert executor.calls[0][0] == "revoke"


def test_execute_restore_uses_executor():
    action = make_action(
        action_type="membership_restore",
        membership_action="restore",
    )

    executor = FakeExecutor()

    result = (
        service
        .execute_production_membership_action(
            action=action,
            executor=executor,
        )
    )

    assert result.success is True
    assert executor.calls[0][0] == "restore"
