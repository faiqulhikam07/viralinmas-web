"""Opt-in real PostgreSQL proof on a newly created, disposable database.

CI enables this explicitly. Never reset/drop the configured database and never
downgrade base: rollback is limited to the three KlikQRIS additive columns.
"""

import os
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url


PREVIOUS = "7a8b9c0d1e2f"
REVISION = "b2c3d4e5f6a7"
BACKEND = Path(__file__).resolve().parents[1]
COLUMNS = {"qr_payload", "payable_amount", "provider_payload"}


def test_klikqris_one_step_postgres_migration_roundtrip():
    if os.getenv("KLIKQRIS_MIGRATION_POSTGRES_TEST") != "1":
        pytest.skip("Requires explicit disposable PostgreSQL migration opt-in")
    url = make_url(os.environ["DATABASE_URL"])
    assert os.getenv("APP_ENV") == "test", "Migration proof requires APP_ENV=test"
    assert url.drivername == "postgresql+psycopg", "Requires PostgreSQL psycopg test URL"
    assert url.host in {"localhost", "127.0.0.1", "::1"}, "Requires loopback test server"
    assert url.database == "viralinmas_test", "Requires the dedicated CI/test database"

    database = "klikqris_migration_test_" + uuid4().hex
    isolated_url = url.set(database=database)
    admin = create_engine(url, isolation_level="AUTOCOMMIT")
    isolated = create_engine(isolated_url)
    created = False

    def run_alembic(*args):
        env = {
            **os.environ,
            "APP_ENV": "test",
            "DATABASE_URL": isolated_url.render_as_string(hide_password=False),
            "TELEGRAM_LIVE_EXECUTION": "false",
            "COMMERCE_PAYMENT_GATEWAY_ENABLED": "false",
        }
        result = subprocess.run(
            [sys.executable, "-m", "alembic", *args],
            cwd=BACKEND, env=env, capture_output=True, text=True, timeout=180,
        )
        # No URL/credential may reach logs, including on a command failure.
        output = result.stdout + result.stderr
        for secret in (
            isolated_url.render_as_string(hide_password=False),
            url.render_as_string(hide_password=False),
            url.password,
        ):
            if secret:
                output = output.replace(secret, "<redacted>")
        assert result.returncode == 0, output
        print("alembic", " ".join(args), "PASS")
        if args[0] in {"current", "check"}:
            print(output.strip())
        return output

    def inspect_schema(expected_revision, *, present):
        with isolated.connect() as connection:
            assert connection.scalar(text("SELECT version_num FROM alembic_version")) == expected_revision
            rows = connection.execute(text(
                "SELECT column_name, data_type, is_nullable, column_default, "
                "character_maximum_length FROM information_schema.columns "
                "WHERE table_schema='public' AND table_name='commerce_payments'"
            )).all()
        columns = {row[0]: row[1:] for row in rows}
        if present:
            assert columns["qr_payload"] == ("character varying", "YES", None, 2048)
            assert columns["payable_amount"] == ("bigint", "YES", None, None)
            assert columns["provider_payload"] == ("json", "YES", None, None)
        else:
            assert COLUMNS.isdisjoint(columns)
        print("Schema", expected_revision, "columns", "present" if present else "absent", "PASS")

    try:
        with admin.connect() as connection:
            print("PostgreSQL", connection.scalar(text("SHOW server_version")))
            # Only a locally generated identifier can be created/dropped.
            identifier = connection.dialect.identifier_preparer.quote(database)
            connection.exec_driver_sql(f"CREATE DATABASE {identifier}")
            created = True
        run_alembic("upgrade", PREVIOUS)
        inspect_schema(PREVIOUS, present=False)
        run_alembic("upgrade", REVISION)
        inspect_schema(REVISION, present=True)
        assert f"{REVISION} (head)" in run_alembic("current")
        assert "No new upgrade operations detected." in run_alembic("check")
        run_alembic("downgrade", PREVIOUS)
        inspect_schema(PREVIOUS, present=False)
        run_alembic("upgrade", "head")
        inspect_schema(REVISION, present=True)
        assert f"{REVISION} (head)" in run_alembic("current")
        assert "No new upgrade operations detected." in run_alembic("check")
    finally:
        isolated.dispose()
        try:
            if created:
                with admin.connect() as connection:
                    identifier = connection.dialect.identifier_preparer.quote(database)
                    connection.exec_driver_sql(f"DROP DATABASE {identifier}")
                print("Disposable migration database removed")
        finally:
            admin.dispose()
