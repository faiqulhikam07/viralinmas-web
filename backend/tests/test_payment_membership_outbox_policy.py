from types import SimpleNamespace

from app.services import (
    payment_membership_write_service as service,
)


def set_settings(
    monkeypatch,
    *,
    app_env,
    live=False,
    membership=False,
):
    monkeypatch.setattr(
        service,
        "settings",
        SimpleNamespace(
            app_env=app_env,
            telegram_live_execution=live,
            telegram_membership_execution_enabled=(
                membership
            ),
        ),
    )


def test_development_is_never_executable(
    monkeypatch,
):
    set_settings(
        monkeypatch,
        app_env="development",
        live=True,
        membership=True,
    )

    policy = (
        service
        .get_membership_outbox_policy()
    )

    assert policy == {
        "environment": "development",
        "execution_enabled": False,
    }


def test_staging_is_never_executable(
    monkeypatch,
):
    set_settings(
        monkeypatch,
        app_env="staging",
        live=True,
        membership=True,
    )

    policy = (
        service
        .get_membership_outbox_policy()
    )

    assert policy == {
        "environment": "staging",
        "execution_enabled": False,
    }


def test_production_locked_by_default(
    monkeypatch,
):
    set_settings(
        monkeypatch,
        app_env="production",
    )

    policy = (
        service
        .get_membership_outbox_policy()
    )

    assert policy == {
        "environment": "production",
        "execution_enabled": False,
    }


def test_production_live_gate_alone_not_enough(
    monkeypatch,
):
    set_settings(
        monkeypatch,
        app_env="production",
        live=True,
        membership=False,
    )

    assert (
        service
        .get_membership_outbox_policy()
        ["execution_enabled"]
        is False
    )


def test_production_membership_gate_alone_not_enough(
    monkeypatch,
):
    set_settings(
        monkeypatch,
        app_env="production",
        live=False,
        membership=True,
    )

    assert (
        service
        .get_membership_outbox_policy()
        ["execution_enabled"]
        is False
    )


def test_production_requires_both_gates(
    monkeypatch,
):
    set_settings(
        monkeypatch,
        app_env="production",
        live=True,
        membership=True,
    )

    policy = (
        service
        .get_membership_outbox_policy()
    )

    assert policy == {
        "environment": "production",
        "execution_enabled": True,
    }
