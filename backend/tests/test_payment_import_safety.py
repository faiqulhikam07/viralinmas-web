from types import SimpleNamespace

import pytest

from scripts import import_payment_sqlite as importer


def set_target(
    monkeypatch,
    *,
    database,
    app_env,
    production_database="",
    allow_production=False,
):
    engine = SimpleNamespace(
        url=SimpleNamespace(
            database=database,
            drivername="postgresql+psycopg",
        )
    )

    settings = SimpleNamespace(
        app_env=app_env,
        payment_import_production_database=(
            production_database
        ),
        payment_import_allow_production=(
            allow_production
        ),
    )

    monkeypatch.setattr(
        importer,
        "engine",
        engine,
    )

    monkeypatch.setattr(
        importer,
        "settings",
        settings,
    )


def test_dev_target_allowed(monkeypatch):
    set_target(
        monkeypatch,
        database="viralinmas_dev",
        app_env="development",
    )

    importer.verify_target_database()


def test_staging_target_allowed(monkeypatch):
    set_target(
        monkeypatch,
        database="viralinmas_staging",
        app_env="staging",
    )

    importer.verify_target_database()


def test_staging_env_mismatch_blocked(
    monkeypatch,
):
    set_target(
        monkeypatch,
        database="viralinmas_staging",
        app_env="development",
    )

    with pytest.raises(SystemExit):
        importer.verify_target_database()


def test_arbitrary_database_blocked(
    monkeypatch,
):
    set_target(
        monkeypatch,
        database="something_else",
        app_env="development",
    )

    with pytest.raises(SystemExit):
        importer.verify_target_database()


def test_production_requires_database_name(
    monkeypatch,
):
    set_target(
        monkeypatch,
        database="viralinmas_prod",
        app_env="production",
        allow_production=True,
    )

    with pytest.raises(SystemExit):
        importer.verify_target_database()


def test_production_requires_exact_database(
    monkeypatch,
):
    set_target(
        monkeypatch,
        database="wrong_prod",
        app_env="production",
        production_database="viralinmas_prod",
        allow_production=True,
    )

    with pytest.raises(SystemExit):
        importer.verify_target_database()


def test_production_requires_explicit_unlock(
    monkeypatch,
):
    set_target(
        monkeypatch,
        database="viralinmas_prod",
        app_env="production",
        production_database="viralinmas_prod",
        allow_production=False,
    )

    with pytest.raises(SystemExit):
        importer.verify_target_database()


def test_production_blocks_replace(
    monkeypatch,
):
    set_target(
        monkeypatch,
        database="viralinmas_prod",
        app_env="production",
        production_database="viralinmas_prod",
        allow_production=True,
    )

    with pytest.raises(SystemExit):
        importer.verify_target_database(
            replace=True,
        )


def test_production_allowed_when_all_gates_match(
    monkeypatch,
):
    set_target(
        monkeypatch,
        database="viralinmas_prod",
        app_env="production",
        production_database="viralinmas_prod",
        allow_production=True,
    )

    importer.verify_target_database(
        replace=False,
    )


def test_production_dry_run_allowed_while_locked(
    monkeypatch,
):
    set_target(
        monkeypatch,
        database="viralinmas_prod",
        app_env="production",
        production_database="viralinmas_prod",
        allow_production=False,
    )

    importer.verify_target_database(
        dry_run=True,
    )
