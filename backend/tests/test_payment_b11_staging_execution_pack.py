"""B11D controlled staging reject execution pack — focused tests.

No database and no Telegram client is used here. These cover the
fail-closed gates that must reject BEFORE any I/O:

  * staging preflight (APP_ENV, identity, port, allowlists, redaction)
  * B11 PostgreSQL test port contract
  * staging seeder authority gates
  * worker CLI controlled job budget

Real PostgreSQL behaviour (seed / verify / rerun) lives in
``test_payment_b11_postgres.py``.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from sqlalchemy.engine import make_url

from b11_postgres_guard import (
    DEFAULT_TEST_PORT,
    TEST_PORT_ENV,
    expected_test_port,
    database_identity_errors,
    assert_safe_b11_test_database,
    UnsafeB11TestDatabaseError,
)

from scripts import b11_transaction_staging_preflight as preflight
from scripts import seed_b11_transaction_staging_reject as seeder
from scripts import telegram_transaction_worker_staging_e2e as staging_cli
from app.services import payment_transaction_staging_guard as guard


STAGING_USER_ID = 9117771
STAGING_PACKAGE_ID = 777
STAGING_CHAT_ID = -100777
STAGING_STATIC_LINK = "https://t.me/+b11-staging-static"

# The documented dedicated LIVE STAGING identity (docker-compose.b11-staging.yml).
# Distinct from the automated test contract (55443 / viralinmas_b11_test).
LIVE_STAGING_HOST = "127.0.0.1"
LIVE_STAGING_PORT = 55445
LIVE_STAGING_DATABASE = "viralinmas_b11_staging"
LIVE_STAGING_USER = "viralinmas_b11_staging"

STAGING_PASSWORD = "sup3r-secret-staging-pw"
STAGING_TOKEN = "123456:SUPERSECRETSTAGINGTOKEN"


TELEGRAM_FALSE_FLAGS = (
    "TELEGRAM_LIVE_EXECUTION",
    "TELEGRAM_TRANSACTION_EXECUTION_ENABLED",
    "TELEGRAM_MEMBERSHIP_EXECUTION_ENABLED",
    "TELEGRAM_BROADCAST_EXECUTION_ENABLED",
    "TELEGRAM_HEALTHCHECK_ENABLED",
)


def _false_telegram_env() -> dict[str, str]:
    return {flag: "false" for flag in TELEGRAM_FALSE_FLAGS}


def _b11_url(
    port: int | None = DEFAULT_TEST_PORT,
    *,
    host: str = "127.0.0.1",
    database: str = "viralinmas_b11_test",
    user: str = "viralinmas_b11",
) -> str:
    authority = f"{user}:pw@{host}"
    if port is not None:
        authority = f"{authority}:{port}"
    return f"postgresql+psycopg://{authority}/{database}"


def _staging_url(
    *,
    host: str = "staging-db",
    port: int = 55443,
    database: str = "viralinmas_staging",
    user: str = "viralinmas_staging",
    password: str = STAGING_PASSWORD,
) -> str:
    return (
        f"postgresql+psycopg://{user}:{password}@{host}:{port}/{database}"
    )


def _staging_settings(**overrides):
    values = {
        "app_env": "staging",
        "telegram_transaction_staging_db_name": "viralinmas_staging",
        "telegram_transaction_staging_db_host": "staging-db",
        "telegram_transaction_staging_db_port": 55443,
        "telegram_transaction_staging_db_user": "viralinmas_staging",
        "payment_import_production_database": "viralinmas_production",
        "telegram_payment_bot_token": SimpleNamespace(
            get_secret_value=lambda: STAGING_TOKEN
        ),
        "telegram_live_execution": True,
        "telegram_transaction_staging_execution_enabled": True,
        "telegram_transaction_staging_expected_bot_id": 424242,
        "telegram_transaction_staging_user_ids": str(STAGING_USER_ID),
        "telegram_transaction_staging_package_ids": str(STAGING_PACKAGE_ID),
        "telegram_transaction_staging_chat_ids": str(STAGING_CHAT_ID),
        "telegram_transaction_staging_static_links": "",
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def _package(**overrides):
    values = {
        "id": STAGING_PACKAGE_ID,
        "nama": "B11 Staging Package",
        "harga": 50000,
        "is_visible": 1,
        "link": None,
        "group_id": STAGING_CHAT_ID,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


class _FakeMappings:
    def __init__(self, row):
        self._row = row

    def one(self):
        return self._row


class _FakeResult:
    def __init__(self, row):
        self._row = row

    def mappings(self):
        return _FakeMappings(self._row)


class _FakeConnection:
    """A connection whose server identity the caller chooses."""

    def __init__(self, row):
        self._row = row
        self.executed = 0

    def execute(self, *args, **kwargs):
        self.executed += 1
        return _FakeResult(self._row)


def _connected_row(**overrides):
    row = {
        "db_name": "viralinmas_b11_staging",
        "db_user": "viralinmas_b11_staging",
        "server_addr": "172.17.0.2",
        "server_port": 5432,
        "setting_port": 5432,
    }
    row.update(overrides)
    return row


def _ok_prover():
    return None


def _preflight(
    settings_obj=None,
    *,
    engine_url=None,
    packages=None,
    loader=None,
    prover=_ok_prover,
):
    if loader is None and packages is not None:
        loader = lambda ids: packages  # noqa: E731
    return preflight.evaluate_staging_preflight(
        settings_obj=settings_obj or _staging_settings(),
        engine_url=engine_url or make_url(_staging_url()),
        identity_prover=prover,
        package_loader=loader,
    )


# =====================================================
# PREFLIGHT
# =====================================================


def test_preflight_rejects_production_app_env():
    report = _preflight(_staging_settings(app_env="production"))
    assert not report.ok
    assert any("APP_ENV" in reason for reason in report.failures)


def test_preflight_rejects_test_app_env_for_live_staging():
    report = _preflight(_staging_settings(app_env="test"))
    assert not report.ok
    assert any("APP_ENV" in reason for reason in report.failures)


def test_preflight_rejects_sqlite_database():
    report = _preflight(engine_url=make_url("sqlite:///b11.db"))
    assert not report.ok
    assert any("PostgreSQL" in reason for reason in report.failures)


@pytest.mark.parametrize(
    "engine_url",
    [
        _staging_url(host="evil-db"),
        _staging_url(port=55555),
        _staging_url(database="viralinmas_production"),
        _staging_url(user="someone-else"),
    ],
)
def test_preflight_rejects_wrong_staging_identity(engine_url):
    report = _preflight(engine_url=make_url(engine_url))
    assert not report.ok
    assert any("staging identity" in reason for reason in report.failures)


def test_preflight_rejects_missing_bot_token():
    report = _preflight(
        _staging_settings(telegram_payment_bot_token=None)
    )
    assert not report.ok
    assert any("BOT_TOKEN" in reason for reason in report.failures)


def test_preflight_rejects_zero_expected_bot_id():
    report = _preflight(
        _staging_settings(
            telegram_transaction_staging_expected_bot_id=0
        )
    )
    assert not report.ok
    assert any("EXPECTED_BOT_ID" in reason for reason in report.failures)


def test_preflight_rejects_empty_user_allowlist():
    report = _preflight(
        _staging_settings(telegram_transaction_staging_user_ids="")
    )
    assert not report.ok
    assert any("USER_ALLOWLIST" in reason for reason in report.failures)


def test_preflight_rejects_empty_package_allowlist():
    report = _preflight(
        _staging_settings(telegram_transaction_staging_package_ids="")
    )
    assert not report.ok
    assert any(
        "PACKAGE_ALLOWLIST" in reason for reason in report.failures
    )


def test_preflight_accepts_valid_configuration():
    report = _preflight(packages=[_package()])
    assert report.ok, report.render()
    rendered = report.render()
    assert "APP_ENV: VALID" in rendered
    assert "DATABASE: VALID staging identity" in rendered
    assert "BOT_TOKEN: PRESENT" in rendered
    assert "EXPECTED_BOT_ID: VALID" in rendered
    assert "PACKAGE_ALLOWLIST: PRESENT" in rendered
    assert "VERDICT: PASS" in rendered


def test_preflight_output_never_contains_secrets():
    report = _preflight(packages=[_package()])
    rendered = report.render()
    assert STAGING_PASSWORD not in rendered
    assert STAGING_TOKEN not in rendered
    assert "password" not in rendered.lower()


def test_preflight_rejects_retired_target_package():
    report = _preflight(packages=[_package(is_visible=0)])
    assert not report.ok
    assert any("retired" in reason for reason in report.failures)


def test_preflight_rejects_uncovered_delivery_target():
    report = _preflight(
        packages=[_package(link=None, group_id=-999999)]
    )
    assert not report.ok
    assert any(
        "CHAT_IDS" in reason or "group" in reason
        for reason in report.failures
    )


def test_preflight_rejects_unresolved_packages():
    report = _preflight(packages=None, loader=None)
    assert not report.ok
    assert any("TARGET_PACKAGES" in reason for reason in report.failures)


# =====================================================
# CONNECTED DATABASE IDENTITY
# =====================================================


def test_preflight_fails_without_connected_identity_proof():
    report = _preflight(packages=[_package()], prover=None)
    assert not report.ok
    assert any("CONNECTED_DB" in reason for reason in report.failures)


def test_preflight_fails_when_connected_identity_mismatches():
    def bad_prover():
        raise guard.StagingIdentityError("connected database mismatch")

    report = _preflight(packages=[_package()], prover=bad_prover)
    assert not report.ok
    assert any("CONNECTED_DB" in reason for reason in report.failures)


def test_preflight_never_proves_identity_before_url_identity():
    """An unproven URL identity must not open a connection at all."""
    calls: list[int] = []

    def counting_prover():
        calls.append(1)

    report = _preflight(
        engine_url=make_url("sqlite:///b11.db"),
        packages=[_package()],
        prover=counting_prover,
    )
    assert not report.ok
    assert calls == []
    assert any(
        label == "CONNECTED_DB" and status == "NOT EVALUATED"
        for label, status in report.checks
    )


def test_connected_identity_accepts_matching_database_and_user():
    connection = _FakeConnection(_connected_row())
    identity = guard.assert_connected_staging_identity(
        connection,
        expected_database="viralinmas_b11_staging",
        expected_user="viralinmas_b11_staging",
    )
    assert identity.database == "viralinmas_b11_staging"
    assert identity.user == "viralinmas_b11_staging"
    assert connection.executed == 1


def test_connected_identity_accepts_container_internal_port():
    """A container reports its INTERNAL 5432; the host port differs."""
    connection = _FakeConnection(
        _connected_row(server_port=5432, setting_port=5432)
    )
    identity = guard.assert_connected_staging_identity(
        connection,
        expected_database="viralinmas_b11_staging",
        expected_user="viralinmas_b11_staging",
    )
    assert identity.server_port == 5432
    assert identity.setting_port == 5432


def test_connected_identity_rejects_unexpected_database():
    connection = _FakeConnection(_connected_row(db_name="viralinmas_dev"))
    with pytest.raises(guard.StagingIdentityError):
        guard.assert_connected_staging_identity(
            connection,
            expected_database="viralinmas_b11_staging",
            expected_user="viralinmas_b11_staging",
        )


def test_connected_identity_rejects_unexpected_user():
    connection = _FakeConnection(_connected_row(db_user="postgres"))
    with pytest.raises(guard.StagingIdentityError):
        guard.assert_connected_staging_identity(
            connection,
            expected_database="viralinmas_b11_staging",
            expected_user="viralinmas_b11_staging",
        )


def test_connected_identity_rejects_globally_routable_server():
    connection = _FakeConnection(_connected_row(server_addr="8.8.8.8"))
    with pytest.raises(guard.StagingIdentityError):
        guard.assert_connected_staging_identity(
            connection,
            expected_database="viralinmas_b11_staging",
            expected_user="viralinmas_b11_staging",
        )


def test_connected_identity_accepts_loopback_server():
    connection = _FakeConnection(_connected_row(server_addr="127.0.0.1"))
    guard.assert_connected_staging_identity(
        connection,
        expected_database="viralinmas_b11_staging",
        expected_user="viralinmas_b11_staging",
    )


# =====================================================
# CONFIG ISOLATION — B11 transaction staging vs payment import
# =====================================================


IMPORT_SETTINGS = {
    "payment_import_staging_database": "import-rehearsal-db",
    "payment_import_staging_host": "import-rehearsal-host",
    "payment_import_staging_port": 9999,
    "payment_import_staging_user": "import-rehearsal-user",
}


def _live_staging_url(**overrides) -> str:
    values = {
        "host": LIVE_STAGING_HOST,
        "port": LIVE_STAGING_PORT,
        "database": LIVE_STAGING_DATABASE,
        "user": LIVE_STAGING_USER,
    }
    values.update(overrides)
    return _staging_url(**values)


def _live_staging_settings(**overrides):
    return _staging_settings(
        telegram_transaction_staging_db_host=LIVE_STAGING_HOST,
        telegram_transaction_staging_db_port=LIVE_STAGING_PORT,
        telegram_transaction_staging_db_name=LIVE_STAGING_DATABASE,
        telegram_transaction_staging_db_user=LIVE_STAGING_USER,
        **overrides,
    )


def test_b11_staging_identity_comes_from_its_own_settings():
    expected = guard.configured_staging_identity(_staging_settings())
    assert expected.database == "viralinmas_staging"
    assert expected.host == "staging-db"
    assert expected.port == 55443
    assert expected.user == "viralinmas_staging"


def test_b11_staging_identity_defaults_fail_closed():
    """Unset settings stay empty/zero, never localhost or a default port."""
    expected = guard.configured_staging_identity(SimpleNamespace())
    assert expected.database == ""
    assert expected.host == ""
    assert expected.port == 0
    assert expected.user == ""


def test_payment_import_staging_settings_do_not_arm_b11_staging():
    """Garbage import settings must not change the B11 verdict either way."""
    report = _preflight(
        _staging_settings(**IMPORT_SETTINGS), packages=[_package()]
    )
    assert report.ok, report.render()
    assert guard.configured_staging_identity(_staging_settings(**IMPORT_SETTINGS)).port == 55443


def test_payment_import_staging_settings_are_never_rewritten():
    settings_obj = _staging_settings(**IMPORT_SETTINGS)
    _preflight(settings_obj, packages=[_package()])
    for name, value in IMPORT_SETTINGS.items():
        assert getattr(settings_obj, name) == value


@pytest.mark.parametrize(
    "overrides",
    [
        {"telegram_transaction_staging_db_host": ""},
        {"telegram_transaction_staging_db_port": 0},
        {"telegram_transaction_staging_db_name": ""},
        {"telegram_transaction_staging_db_user": ""},
    ],
)
def test_b11_staging_identity_missing_value_fails_closed(overrides):
    report = _preflight(
        _staging_settings(**overrides), packages=[_package()]
    )
    assert not report.ok
    assert any("staging identity" in reason for reason in report.failures)


def test_payment_import_staging_settings_do_not_unlock_b11_identity():
    """Import settings must not arm OR disarm the B11 identity check."""
    report = _preflight(
        _live_staging_settings(**IMPORT_SETTINGS),
        engine_url=make_url(_b11_url()),
        packages=[_package()],
    )
    assert not report.ok
    assert any("staging identity" in reason for reason in report.failures)


def test_live_staging_contract_identity_passes_preflight():
    report = _preflight(
        _live_staging_settings(),
        engine_url=make_url(_live_staging_url()),
        packages=[_package()],
    )
    assert report.ok, report.render()


def test_live_staging_contract_matches_compose():
    """The documented contract must be the identity the compose file creates."""
    compose_path = (
        Path(__file__).resolve().parents[2] / "docker-compose.b11-staging.yml"
    )
    compose = yaml.safe_load(compose_path.read_text(encoding="utf-8"))
    service = next(iter(compose["services"].values()))

    assert service["ports"] == [f"127.0.0.1:{LIVE_STAGING_PORT}:5432"]
    assert service["environment"]["POSTGRES_DB"] == LIVE_STAGING_DATABASE
    assert service["environment"]["POSTGRES_USER"] == LIVE_STAGING_USER


# =====================================================
# AUTOMATED TEST DB vs CONTROLLED LIVE STAGING
# =====================================================


def test_staging_guard_refuses_b11_automated_test_database():
    """The live staging world must never accept the automated test DB."""
    errors = guard.staging_identity_errors(
        app_env="staging",
        database_url="postgresql+psycopg://viralinmas_b11:pw@127.0.0.1:55443/viralinmas_b11_test",
        expected_database="viralinmas_b11_staging",
        expected_host="127.0.0.1",
        expected_port=55445,
        expected_user="viralinmas_b11_staging",
        production_database="viralinmas_production",
    )
    assert errors
    assert any("database" in error.lower() for error in errors)
    assert any("port" in error.lower() for error in errors)
    assert any("username" in error.lower() for error in errors)


def test_live_staging_preflight_refuses_automated_test_database():
    """Armed with the live staging identity, the automated test DB is refused."""
    report = _preflight(
        _live_staging_settings(),
        engine_url=make_url(_b11_url()),
        packages=[_package()],
    )
    assert not report.ok
    assert any("staging identity" in reason for reason in report.failures)


def test_automated_test_guard_refuses_live_staging_database():
    """And the automated test world must never accept live staging."""
    errors = database_identity_errors(
        database_url="postgresql+psycopg://viralinmas_b11_staging:pw@127.0.0.1:55445/viralinmas_b11_staging",
        app_env="test",
        env=_false_telegram_env(),
    )
    assert errors
    assert any("port must be exactly 55443" in error for error in errors)
    assert any("viralinmas_b11_test" in error for error in errors)
    assert any("viralinmas_b11" in error for error in errors)


def test_live_staging_compose_is_distinct_from_automated_test():
    compose_path = (
        Path(__file__).resolve().parents[2] / "docker-compose.b11-staging.yml"
    )
    compose = yaml.safe_load(compose_path.read_text(encoding="utf-8"))

    services = compose["services"]
    assert len(services) == 1
    service = next(iter(services.values()))

    assert service["environment"]["POSTGRES_DB"] != "viralinmas_b11_test"
    assert service["environment"]["POSTGRES_USER"] != "viralinmas_b11"
    assert service["container_name"] != "viralinmas-postgres-b11-test"

    (binding,) = service["ports"]
    assert binding.startswith("127.0.0.1:")
    host_port = int(binding.split(":")[1])
    assert host_port != DEFAULT_TEST_PORT

    assert service["restart"] == "no"
    assert service["environment"]["POSTGRES_DB"] == "viralinmas_b11_staging"
    assert service["environment"]["POSTGRES_USER"] == "viralinmas_b11_staging"


def test_live_staging_port_does_not_collide_with_other_stacks():
    """55443 = b11 test, 55444 = b14; live staging must pick its own."""
    compose_path = (
        Path(__file__).resolve().parents[2] / "docker-compose.b11-staging.yml"
    )
    compose = yaml.safe_load(compose_path.read_text(encoding="utf-8"))
    service = next(iter(compose["services"].values()))
    (binding,) = service["ports"]
    host_port = int(binding.split(":")[1])
    assert host_port not in {DEFAULT_TEST_PORT, 55444, 55432, 5432}


# =====================================================
# B11 POSTGRES PORT CONTRACT
# =====================================================


def test_b11_guard_accepts_contract_port():
    env = _false_telegram_env()
    identity = assert_safe_b11_test_database(
        database_url=_b11_url(DEFAULT_TEST_PORT),
        app_env="test",
        env=env,
    )
    assert identity.port == DEFAULT_TEST_PORT
    assert identity.port == 55443
    assert identity.database == "viralinmas_b11_test"
    assert identity.user == "viralinmas_b11"


def test_b11_guard_rejects_default_native_port():
    errors = database_identity_errors(
        database_url=_b11_url(5432),
        app_env="test",
        env=_false_telegram_env(),
    )
    assert any("port must be exactly 55443" in error for error in errors)


def test_b11_guard_rejects_arbitrary_port():
    errors = database_identity_errors(
        database_url=_b11_url(6543),
        app_env="test",
        env=_false_telegram_env(),
    )
    assert any("port must be exactly 55443" in error for error in errors)


def test_b11_guard_rejects_missing_port():
    errors = database_identity_errors(
        database_url=_b11_url(None),
        app_env="test",
        env=_false_telegram_env(),
    )
    assert any("port explicitly" in error for error in errors)


def test_b11_guard_honours_explicit_port_statement():
    env = {**_false_telegram_env(), TEST_PORT_ENV: "55999"}
    assert expected_test_port(env) == 55999
    assert database_identity_errors(
        database_url=_b11_url(55999),
        app_env="test",
        env=env,
    ) == []
    assert any(
        "port must be exactly 55999" in error
        for error in database_identity_errors(
            database_url=_b11_url(55443),
            app_env="test",
            env=env,
        )
    )


def test_b11_guard_rejects_blank_port_statement():
    env = {**_false_telegram_env(), TEST_PORT_ENV: "  "}
    with pytest.raises(UnsafeB11TestDatabaseError):
        expected_test_port(env)


def test_b11_guard_rejects_live_telegram_flags():
    env = _false_telegram_env()
    env["TELEGRAM_LIVE_EXECUTION"] = "true"
    errors = database_identity_errors(
        database_url=_b11_url(),
        app_env="test",
        env=env,
    )
    assert any("TELEGRAM_LIVE_EXECUTION" in error for error in errors)


# =====================================================
# SEEDER AUTHORITY GATES
# =====================================================


def _seed_allowed(settings_obj=None, *, engine_url=None, package=None, **kwargs):
    seeder.assert_staging_seed_allowed(
        settings_obj=settings_obj or _staging_settings(),
        engine_url=engine_url or make_url(_staging_url()),
        user_id=kwargs.pop("user_id", STAGING_USER_ID),
        package_id=kwargs.pop("package_id", STAGING_PACKAGE_ID),
        package=package if package is not None else _package(link=None),
    )


def test_seeder_blocks_user_outside_allowlist():
    with pytest.raises(seeder.StagingSeedError):
        _seed_allowed(
            _staging_settings(telegram_transaction_staging_user_ids="1234")
        )


def test_seeder_blocks_package_outside_allowlist():
    with pytest.raises(seeder.StagingSeedError):
        _seed_allowed(
            _staging_settings(
                telegram_transaction_staging_package_ids="9999"
            )
        )


def test_seeder_blocks_invalid_delivery_target():
    with pytest.raises(seeder.StagingSeedError):
        _seed_allowed(package=_package(link=None, group_id=-424242))


def test_seeder_blocks_retired_package():
    with pytest.raises(seeder.StagingSeedError):
        _seed_allowed(package=_package(is_visible=0))


def test_seeder_blocks_unarmed_staging_execution():
    with pytest.raises(seeder.StagingSeedError):
        _seed_allowed(
            _staging_settings(telegram_live_execution=False)
        )
    with pytest.raises(seeder.StagingSeedError):
        _seed_allowed(
            _staging_settings(
                telegram_transaction_staging_execution_enabled=False
            )
        )


def test_seeder_blocks_production_and_non_staging_identity():
    with pytest.raises(guard.StagingIdentityError):
        _seed_allowed(engine_url=make_url(_staging_url(database="viralinmas")))

    with pytest.raises(guard.StagingIdentityError):
        _seed_allowed(_staging_settings(app_env="production"))


class _ExplodingDb:
    """Any attribute access means the guard ran too late."""

    def __getattr__(self, name):
        raise AssertionError(
            f"seeder touched the database before the guard: {name}"
        )


def test_seeder_guards_before_any_database_access():
    """An unsafe environment must be refused without a single query."""
    with pytest.raises(guard.StagingIdentityError):
        seeder.seed_staging_reject_fixture(
            db=_ExplodingDb(),
            settings_obj=_staging_settings(app_env="production"),
            engine_url=make_url(_staging_url()),
            user_id=STAGING_USER_ID,
            package_id=STAGING_PACKAGE_ID,
            fixture_key="one",
        )

    with pytest.raises(guard.StagingIdentityError):
        seeder.seed_staging_reject_fixture(
            db=_ExplodingDb(),
            settings_obj=_staging_settings(),
            engine_url=make_url(_staging_url(database="viralinmas")),
            user_id=STAGING_USER_ID,
            package_id=STAGING_PACKAGE_ID,
            fixture_key="one",
        )

    with pytest.raises(seeder.StagingSeedError):
        seeder.seed_staging_reject_fixture(
            db=_ExplodingDb(),
            settings_obj=_staging_settings(telegram_live_execution=False),
            engine_url=make_url(_staging_url()),
            user_id=STAGING_USER_ID,
            package_id=STAGING_PACKAGE_ID,
            fixture_key="one",
        )


def test_seeder_fixture_keys_are_namespaced():
    assert (
        seeder.fixture_transaction_code("one")
        == "B11-STAGING-REJECT-one"
    )
    assert (
        seeder.fixture_idempotency_key("one")
        == "b11-staging:reject:one"
    )


# =====================================================
# WORKER CLI CONTROLLED JOB BUDGET
# =====================================================


def _args(**overrides):
    values = {"max_jobs": 1, "allow_multi_job": False}
    values.update(overrides)
    return SimpleNamespace(**values)


def test_worker_cli_default_max_jobs_is_one():
    assert staging_cli.CONTROLLED_MAX_JOBS == 1


def test_worker_cli_accepts_single_job():
    staging_cli.assert_controlled_job_budget(_args(max_jobs=1))


def test_worker_cli_rejects_zero_or_negative_jobs():
    with pytest.raises(SystemExit):
        staging_cli.assert_controlled_job_budget(_args(max_jobs=0))
    with pytest.raises(SystemExit):
        staging_cli.assert_controlled_job_budget(_args(max_jobs=-3))


def test_worker_cli_rejects_multi_job_without_acknowledgement():
    with pytest.raises(SystemExit):
        staging_cli.assert_controlled_job_budget(_args(max_jobs=5))


def test_worker_cli_allows_multi_job_when_acknowledged():
    staging_cli.assert_controlled_job_budget(
        _args(max_jobs=5, allow_multi_job=True)
    )


def test_worker_cli_budget_tolerates_pre_b11_args():
    """Older tests build args without the new flag; defaults must apply."""
    staging_cli.assert_controlled_job_budget(
        SimpleNamespace(max_jobs=1)
    )
    with pytest.raises(SystemExit):
        staging_cli.assert_controlled_job_budget(
            SimpleNamespace(max_jobs=4)
        )
