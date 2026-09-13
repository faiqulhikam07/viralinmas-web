"""B09B PostgreSQL guard: negative / fail-closed proofs.

These tests do NOT need a PostgreSQL server. That is the
point: they prove that the guard REFUSES to reach the
destructive stage, so they must be runnable (and must
pass) before anything is allowed to touch a real
database.

What is proven here
-------------------

1. Stage 1 (environment / DATABASE_URL contract) fails
   WITHOUT opening any connection at all. The engine
   factory is spied on and must never be called:

     - missing/blank B09B_POSTGRES_TEST_HOST
     - mismatched expected host
     - production-like database name
     - wrong expected database
     - wrong expected user
     - wrong expected port
     - missing APP_ENV
     - missing B09B_POSTGRES_TEST marker

2. Stage 2 (connected server identity) fails after only
   read-only identity SELECTs:

     - inet_server_addr() non-loopback
     - inet_server_addr() NULL (socket/unprovable)
     - inet_server_addr() not the expected loopback
       literal
     - current_database() / current_user / database
       owner mismatch
     - two independent connections disagreeing

3. NO ``CREATE SCHEMA`` (and no other DDL) is ever
   executed on any failing path. Every statement the
   guard runs is captured and asserted to be a
   read-only identity query.

4. The guard really does use TWO INDEPENDENT
   CONNECTIONS with distinct ``application_name``
   values, which is what the B09B documentation claims.

5. ``SchemaOwnership`` hardening: one create per
   instance, ``drop()`` clears ownership, and a second
   ``drop()`` does not report success.

The fake engine below is a strict stand-in for
SQLAlchemy: it answers ONLY the guard's identity query
and records every statement it is asked to run.
"""

import re
from pathlib import Path

import pytest

import b09b_postgres_guard as guard
from b09b_postgres_guard import (
    EXPECTED_DATABASE_ENV,
    EXPECTED_HOST_ENV,
    EXPECTED_PORT_ENV,
    EXPECTED_SERVER_ADDR_ENV,
    EXPECTED_USER_ENV,
    FORBIDDEN_URL_PARAMETER_NAMES,
    PUBLIC_SCHEMA_NAME,
    SafeTestIdentity,
    SchemaOwnership,
    TEST_FLAG_NAME,
    UnsafeMigrationSearchPathError,
    UnsafeSchemaNameError,
    UnsafeTestDatabaseError,
    assert_safe_local_test_database,
    assert_url_has_no_search_path_options,
    build_migration_connection_url,
    check_migration_search_path,
    expected_server_addresses,
    normalize_host,
    options_sets_search_path,
)

# =====================================================
# SAFE FAKE ENVIRONMENT VALUES
# =====================================================

GOOD_HOST = "127.0.0.1"
GOOD_PORT = 55439
GOOD_DATABASE = "viralinmas_b09b_test"
GOOD_USER = "viralinmas_b09b"

# Not a real credential: this suite never connects.
FAKE_URL = (
    "postgresql+psycopg://"
    f"{GOOD_USER}:local-test-only@"
    f"{GOOD_HOST}:{GOOD_PORT}/{GOOD_DATABASE}"
)

DDL_PATTERN = re.compile(
    r"\b(create|drop|alter|truncate)\b",
    re.IGNORECASE,
)


def _healthy_row(**overrides):
    row = {
        "db_name": GOOD_DATABASE,
        "db_user": GOOD_USER,
        "server_addr": GOOD_HOST,
        "client_addr": GOOD_HOST,
        "server_port": GOOD_PORT,
        "setting_port": GOOD_PORT,
        "postmaster_start_time": (
            "2026-01-01 00:00:00+00"
        ),
        "database_owner": GOOD_USER,
    }
    row.update(overrides)
    return row


# =====================================================
# STRICT FAKE SQLALCHEMY ENGINE
# =====================================================


class ExecutionLog:
    """Everything the guard tried to execute."""

    def __init__(self):
        self.statements: list[str] = []
        self.engines_created: list[dict] = []
        self.connections_opened = 0

    # -- assertions used by the tests --------------

    @property
    def ddl_statements(self) -> list[str]:
        return [
            sql
            for sql in self.statements
            if DDL_PATTERN.search(sql)
        ]

    def assert_no_ddl(self) -> None:
        assert self.ddl_statements == [], (
            "Guard menjalankan DDL padahal "
            "verifikasi identitas belum lulus: "
            f"{self.ddl_statements!r}"
        )

    def assert_no_create_schema(self) -> None:
        offenders = [
            sql
            for sql in self.statements
            if "create schema" in sql.lower()
        ]

        assert offenders == [], (
            "CREATE SCHEMA dieksekusi walaupun "
            f"guard gagal: {offenders!r}"
        )

    def assert_never_connected(self) -> None:
        assert self.engines_created == [], (
            "Guard membuka engine padahal "
            "kegagalan seharusnya terdeteksi "
            "sebelum koneksi apa pun: "
            f"{self.engines_created!r}"
        )
        assert self.connections_opened == 0

    @property
    def application_names(self) -> list[str]:
        names = []

        for kwargs in self.engines_created:
            options = (
                kwargs.get("connect_args", {})
                or {}
            ).get("options", "")

            match = re.search(
                r"-capplication_name=(\S+)",
                options,
            )

            if match:
                names.append(match.group(1))

        return names


class FakeResult:
    def __init__(self, rows):
        self._rows = rows

    def mappings(self):
        return self

    def one(self):
        if len(self._rows) != 1:
            raise AssertionError(
                "FakeResult.one() dipanggil untuk "
                f"{len(self._rows)} row"
            )
        return dict(self._rows[0])

    def first(self):
        if not self._rows:
            return None
        return dict(self._rows[0])

    def all(self):
        return [dict(row) for row in self._rows]

    def scalar(self):
        if not self._rows:
            return None
        return next(iter(self._rows[0].values()))


class FakeConnection:
    def __init__(self, engine):
        self._engine = engine

    # SQLAlchemy compatibility ---------------------

    def execution_options(self, **kwargs):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def close(self):
        return None

    # behaviour -----------------------------------

    def execute(self, clause, params=None):
        sql = str(clause)

        self._engine.log.statements.append(sql)

        if "inet_server_addr" in sql:
            row = self._engine.next_identity_row()
            return FakeResult([row])

        if "pg_namespace" in sql:
            name = (params or {}).get("name")

            return FakeResult(
                [{"one": 1}]
                if name
                in self._engine.existing_schemas
                else []
            )

        if DDL_PATTERN.search(sql):
            match = re.search(
                r"create schema (\S+)",
                sql,
                re.IGNORECASE,
            )
            if match:
                self._engine.existing_schemas.add(
                    match.group(1)
                )

            match = re.search(
                r"drop schema if exists (\S+)",
                sql,
                re.IGNORECASE,
            )
            if match:
                self._engine.existing_schemas.discard(
                    match.group(1)
                )

            return FakeResult([])

        raise AssertionError(
            f"FakeConnection: SQL tak terduga {sql!r}"
        )


class FakeEngine:
    def __init__(self, state, kwargs):
        self._state = state
        self.log = state.log
        self.existing_schemas = (
            state.existing_schemas
        )
        self.kwargs = kwargs

    def next_identity_row(self):
        return self._state.next_identity_row()

    def connect(self):
        self.log.connections_opened += 1
        return FakeConnection(self)

    def dispose(self):
        return None


class FakeEngineState:
    """Shared state for every engine the guard builds."""

    def __init__(self, identity_rows):
        self.log = ExecutionLog()
        self.existing_schemas: set[str] = set()
        self._identity_rows = list(identity_rows)
        self._index = 0

    def next_identity_row(self):
        if not self._identity_rows:
            raise AssertionError(
                "FakeEngineState: identity row "
                "tidak dikonfigurasi"
            )

        if self._index < len(
            self._identity_rows
        ):
            row = self._identity_rows[
                self._index
            ]
        else:
            row = self._identity_rows[-1]

        self._index += 1

        return row

    def factory(self, url, **kwargs):
        recorded = dict(kwargs)
        recorded["url"] = str(url)

        self.log.engines_created.append(
            recorded
        )

        return FakeEngine(self, kwargs)


# =====================================================
# FIXTURES
# =====================================================


@pytest.fixture
def good_env(monkeypatch):
    """A fully valid stage-1 environment."""
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv(TEST_FLAG_NAME, "1")
    monkeypatch.setenv(
        "DATABASE_URL", FAKE_URL
    )
    monkeypatch.setenv(
        EXPECTED_HOST_ENV, GOOD_HOST
    )
    monkeypatch.setenv(
        EXPECTED_DATABASE_ENV, GOOD_DATABASE
    )
    monkeypatch.setenv(
        EXPECTED_USER_ENV, GOOD_USER
    )
    monkeypatch.setenv(
        EXPECTED_PORT_ENV, str(GOOD_PORT)
    )
    monkeypatch.delenv(
        EXPECTED_SERVER_ADDR_ENV,
        raising=False,
    )


@pytest.fixture
def spy(monkeypatch):
    """Install the fake engine factory.

    Returns a callable that configures the identity rows
    and yields the shared execution log.
    """
    holder: dict[str, FakeEngineState] = {}

    def install(*identity_rows):
        state = FakeEngineState(identity_rows)
        holder["state"] = state

        monkeypatch.setattr(
            guard,
            "create_engine",
            state.factory,
        )

        return state.log

    # Default: no identity row configured, and any
    # connection attempt is still recorded.
    install()

    install.log = holder["state"].log  # type: ignore[attr-defined]

    return install


# =====================================================
# 0. NORMALIZATION CONTRACT
# =====================================================


class TestHostNormalization:
    @pytest.mark.parametrize(
        "raw,expected",
        [
            ("127.0.0.1", "127.0.0.1"),
            ("  127.0.0.1  ", "127.0.0.1"),
            ("LOCALHOST", "localhost"),
            ("[::1]", "::1"),
            ("::1", "::1"),
            ("127.0.0.1/32", "127.0.0.1"),
            (
                "::ffff:127.0.0.1",
                "127.0.0.1",
            ),
            (None, ""),
        ],
    )
    def test_normalization_is_representational_only(
        self, raw, expected
    ):
        assert normalize_host(raw) == expected

    def test_localhost_is_not_folded_into_ip(self):
        """Explicit contract: the operator must state
        the host DATABASE_URL actually uses."""
        assert normalize_host(
            "localhost"
        ) != normalize_host("127.0.0.1")

    def test_localhost_accepts_either_loopback_address(
        self,
    ):
        assert expected_server_addresses(
            "localhost"
        ) == frozenset({"127.0.0.1", "::1"})

    @pytest.mark.parametrize(
        "host,expected",
        [
            ("127.0.0.1", {"127.0.0.1"}),
            ("::1", {"::1"}),
            ("[::1]", {"::1"}),
        ],
    )
    def test_ip_literal_pins_exact_address(
        self, host, expected
    ):
        assert expected_server_addresses(
            host
        ) == frozenset(expected)

    @pytest.mark.parametrize(
        "host",
        [
            "10.0.0.5",
            "db.internal",
            "example.com",
            "192.168.1.10",
        ],
    )
    def test_nonloopback_expected_host_rejected(
        self, host
    ):
        with pytest.raises(
            UnsafeTestDatabaseError
        ):
            expected_server_addresses(host)


# =====================================================
# 1. STAGE 1 - REJECTED WITHOUT ANY CONNECTION
# =====================================================


class TestStageOneFailsBeforeAnyConnection:
    """Every failure here must happen before a socket
    exists, so no DDL is even reachable."""

    def _expect_rejected(self, log, match=None):
        with pytest.raises(
            UnsafeTestDatabaseError,
            match=match,
        ) as exc_info:
            assert_safe_local_test_database()

        log.assert_never_connected()
        log.assert_no_create_schema()
        log.assert_no_ddl()

        return exc_info.value

    # ---- expected host contract ------------------

    def test_missing_expected_host_rejected(
        self, good_env, spy, monkeypatch
    ):
        log = spy(_healthy_row())

        monkeypatch.delenv(
            EXPECTED_HOST_ENV, raising=False
        )

        self._expect_rejected(
            log,
            match=EXPECTED_HOST_ENV,
        )

    def test_blank_expected_host_rejected(
        self, good_env, spy, monkeypatch
    ):
        log = spy(_healthy_row())

        monkeypatch.setenv(
            EXPECTED_HOST_ENV, "   "
        )

        self._expect_rejected(
            log,
            match=EXPECTED_HOST_ENV,
        )

    @pytest.mark.parametrize(
        "expected_host",
        [
            "localhost",
            "::1",
            "127.0.0.2",
        ],
    )
    def test_mismatched_expected_host_rejected(
        self,
        good_env,
        spy,
        monkeypatch,
        expected_host,
    ):
        """DATABASE_URL host is 127.0.0.1; anything
        else, including localhost, is a mismatch."""
        log = spy(_healthy_row())

        monkeypatch.setenv(
            EXPECTED_HOST_ENV, expected_host
        )

        self._expect_rejected(log)

    def test_nonloopback_expected_host_rejected(
        self, good_env, spy, monkeypatch
    ):
        log = spy(_healthy_row())

        monkeypatch.setenv(
            EXPECTED_HOST_ENV, "10.0.0.5"
        )

        self._expect_rejected(log)

    def test_nonloopback_url_host_rejected(
        self, good_env, spy, monkeypatch
    ):
        log = spy(_healthy_row())

        monkeypatch.setenv(
            "DATABASE_URL",
            FAKE_URL.replace(
                GOOD_HOST, "10.0.0.5"
            ),
        )
        monkeypatch.setenv(
            EXPECTED_HOST_ENV, "10.0.0.5"
        )

        self._expect_rejected(log)

    def test_unix_socket_url_rejected(
        self, good_env, spy, monkeypatch
    ):
        """No host means no provable server address."""
        log = spy(_healthy_row())

        monkeypatch.setenv(
            "DATABASE_URL",
            "postgresql+psycopg://"
            f"{GOOD_USER}@/{GOOD_DATABASE}",
        )

        self._expect_rejected(log)

    def test_matching_expected_host_passes_stage_one(
        self, good_env, spy
    ):
        """Positive control: the same environment with
        a matching host reaches stage 2 and succeeds."""
        log = spy(_healthy_row())

        identity = (
            assert_safe_local_test_database()
        )

        assert identity.expected_host == GOOD_HOST
        assert identity.host == GOOD_HOST
        assert (
            identity.connected_server_address
            == GOOD_HOST
        )

        log.assert_no_create_schema()
        log.assert_no_ddl()

    # ---- other mandatory stage-1 gates -----------

    def test_missing_app_env_rejected(
        self, good_env, spy, monkeypatch
    ):
        log = spy(_healthy_row())

        monkeypatch.delenv(
            "APP_ENV", raising=False
        )

        self._expect_rejected(
            log, match="APP_ENV"
        )

    @pytest.mark.parametrize(
        "value",
        ["", "dev", "production", "TEST"],
    )
    def test_wrong_app_env_rejected(
        self, good_env, spy, monkeypatch, value
    ):
        log = spy(_healthy_row())

        monkeypatch.setenv("APP_ENV", value)

        self._expect_rejected(
            log, match="APP_ENV"
        )

    def test_missing_test_marker_rejected(
        self, good_env, spy, monkeypatch
    ):
        log = spy(_healthy_row())

        monkeypatch.delenv(
            TEST_FLAG_NAME, raising=False
        )

        self._expect_rejected(
            log, match=TEST_FLAG_NAME
        )

    @pytest.mark.parametrize(
        "value", ["", "0", "true", "yes"]
    )
    def test_wrong_test_marker_rejected(
        self, good_env, spy, monkeypatch, value
    ):
        log = spy(_healthy_row())

        monkeypatch.setenv(
            TEST_FLAG_NAME, value
        )

        self._expect_rejected(
            log, match=TEST_FLAG_NAME
        )

    @pytest.mark.parametrize(
        "database",
        [
            "viralinmas",
            "viralinmas_prod",
            "viralinmas_production",
            "viralinmas_staging",
            "postgres",
            "template1",
            "app",
            "main",
            "live_db_test",
            "master_test",
        ],
    )
    def test_production_like_database_rejected(
        self, good_env, spy, monkeypatch, database
    ):
        log = spy(_healthy_row())

        monkeypatch.setenv(
            "DATABASE_URL",
            FAKE_URL.replace(
                GOOD_DATABASE, database
            ),
        )
        monkeypatch.setenv(
            EXPECTED_DATABASE_ENV, database
        )

        self._expect_rejected(log)

    def test_database_without_test_fragment_rejected(
        self, good_env, spy, monkeypatch
    ):
        log = spy(_healthy_row())

        monkeypatch.setenv(
            "DATABASE_URL",
            FAKE_URL.replace(
                GOOD_DATABASE, "viralinmas_scratch"
            ),
        )
        monkeypatch.setenv(
            EXPECTED_DATABASE_ENV,
            "viralinmas_scratch",
        )

        self._expect_rejected(log)

    def test_missing_expected_database_rejected(
        self, good_env, spy, monkeypatch
    ):
        log = spy(_healthy_row())

        monkeypatch.delenv(
            EXPECTED_DATABASE_ENV,
            raising=False,
        )

        self._expect_rejected(
            log, match=EXPECTED_DATABASE_ENV
        )

    def test_wrong_expected_database_rejected(
        self, good_env, spy, monkeypatch
    ):
        log = spy(_healthy_row())

        monkeypatch.setenv(
            EXPECTED_DATABASE_ENV,
            "some_other_test_db",
        )

        self._expect_rejected(log)

    def test_missing_expected_user_rejected(
        self, good_env, spy, monkeypatch
    ):
        log = spy(_healthy_row())

        monkeypatch.delenv(
            EXPECTED_USER_ENV, raising=False
        )

        self._expect_rejected(
            log, match=EXPECTED_USER_ENV
        )

    def test_wrong_expected_user_rejected(
        self, good_env, spy, monkeypatch
    ):
        log = spy(_healthy_row())

        monkeypatch.setenv(
            EXPECTED_USER_ENV, "postgres"
        )

        self._expect_rejected(log)

    def test_missing_expected_port_rejected(
        self, good_env, spy, monkeypatch
    ):
        log = spy(_healthy_row())

        monkeypatch.delenv(
            EXPECTED_PORT_ENV, raising=False
        )

        self._expect_rejected(
            log, match=EXPECTED_PORT_ENV
        )

    def test_wrong_expected_port_rejected(
        self, good_env, spy, monkeypatch
    ):
        log = spy(_healthy_row())

        monkeypatch.setenv(
            EXPECTED_PORT_ENV, "5432"
        )

        self._expect_rejected(log)

    def test_non_integer_expected_port_rejected(
        self, good_env, spy, monkeypatch
    ):
        log = spy(_healthy_row())

        monkeypatch.setenv(
            EXPECTED_PORT_ENV, "not-a-port"
        )

        self._expect_rejected(
            log, match=EXPECTED_PORT_ENV
        )

    def test_url_without_port_rejected(
        self, good_env, spy, monkeypatch
    ):
        log = spy(_healthy_row())

        monkeypatch.setenv(
            "DATABASE_URL",
            "postgresql+psycopg://"
            f"{GOOD_USER}:local-test-only@"
            f"{GOOD_HOST}/{GOOD_DATABASE}",
        )

        self._expect_rejected(log)

    def test_empty_database_url_rejected(
        self, good_env, spy, monkeypatch
    ):
        log = spy(_healthy_row())

        monkeypatch.setenv("DATABASE_URL", "")

        self._expect_rejected(
            log, match="DATABASE_URL"
        )

    @pytest.mark.parametrize(
        "url",
        [
            "sqlite+pysqlite:///:memory:",
            "postgresql+psycopg2://"
            "u:p@127.0.0.1:55439/x_test",
            "mysql+pymysql://"
            "u:p@127.0.0.1:3306/x_test",
        ],
    )
    def test_wrong_driver_rejected(
        self, good_env, spy, monkeypatch, url
    ):
        log = spy(_healthy_row())

        monkeypatch.setenv("DATABASE_URL", url)

        self._expect_rejected(log)


# =====================================================
# 2. STAGE 2 - CONNECTED SERVER IDENTITY
# =====================================================


class TestConnectedServerIdentity:
    """Failures here happen after read-only SELECTs
    only. No DDL is ever reached."""

    def _expect_rejected(self, log, match=None):
        with pytest.raises(
            UnsafeTestDatabaseError,
            match=match,
        ) as exc_info:
            assert_safe_local_test_database()

        log.assert_no_create_schema()
        log.assert_no_ddl()

        assert log.connections_opened >= 1, (
            "Stage 2 harus benar-benar bertanya ke "
            "server"
        )

        return exc_info.value

    # ---- inet_server_addr() ----------------------

    @pytest.mark.parametrize(
        "server_addr",
        [
            "10.0.0.5",
            "192.168.1.10",
            "203.0.113.7",
            "172.17.0.2",
            "fe80::1",
        ],
    )
    def test_nonlocal_server_address_rejected(
        self, good_env, spy, server_addr
    ):
        log = spy(
            _healthy_row(
                server_addr=server_addr
            )
        )

        self._expect_rejected(
            log, match="inet_server_addr"
        )

    def test_null_server_address_rejected(
        self, good_env, spy
    ):
        """Unprovable address fails CLOSED.

        A Unix-domain socket (or any connection where
        inet_server_addr() is NULL) cannot prove where
        it landed, so B09B refuses it instead of
        assuming it is local.
        """
        log = spy(_healthy_row(server_addr=None))

        self._expect_rejected(
            log, match="inet_server_addr"
        )

    def test_blank_server_address_rejected(
        self, good_env, spy
    ):
        log = spy(_healthy_row(server_addr="  "))

        self._expect_rejected(
            log, match="inet_server_addr"
        )

    def test_wrong_loopback_literal_rejected(
        self, good_env, spy
    ):
        """Expected host 127.0.0.1 pins the address:
        ::1 is loopback but NOT what was declared."""
        log = spy(_healthy_row(server_addr="::1"))

        self._expect_rejected(
            log, match="inet_server_addr"
        )

    def test_localhost_expected_accepts_ipv6_loopback(
        self, good_env, spy, monkeypatch
    ):
        monkeypatch.setenv(
            "DATABASE_URL",
            FAKE_URL.replace(
                GOOD_HOST, "localhost"
            ),
        )
        monkeypatch.setenv(
            EXPECTED_HOST_ENV, "localhost"
        )

        log = spy(_healthy_row(server_addr="::1"))

        identity = (
            assert_safe_local_test_database()
        )

        assert (
            identity.connected_server_address
            == "::1"
        )
        log.assert_no_ddl()

    def test_bracketed_ipv6_is_normalized(
        self, good_env, spy, monkeypatch
    ):
        monkeypatch.setenv(
            "DATABASE_URL",
            "postgresql+psycopg://"
            f"{GOOD_USER}:local-test-only@"
            f"[::1]:{GOOD_PORT}/{GOOD_DATABASE}",
        )
        monkeypatch.setenv(
            EXPECTED_HOST_ENV, "::1"
        )

        log = spy(
            _healthy_row(
                server_addr="::1",
                client_addr="::1",
            )
        )

        identity = (
            assert_safe_local_test_database()
        )

        assert (
            identity.connected_server_address
            == "::1"
        )
        log.assert_no_ddl()

    def test_masked_address_is_normalized(
        self, good_env, spy
    ):
        log = spy(
            _healthy_row(
                server_addr="127.0.0.1/32"
            )
        )

        identity = (
            assert_safe_local_test_database()
        )

        assert (
            identity.connected_server_address
            == "127.0.0.1"
        )
        log.assert_no_ddl()

    def test_explicit_server_addr_pin_enforced(
        self, good_env, spy, monkeypatch
    ):
        monkeypatch.setenv(
            "DATABASE_URL",
            FAKE_URL.replace(
                GOOD_HOST, "localhost"
            ),
        )
        monkeypatch.setenv(
            EXPECTED_HOST_ENV, "localhost"
        )
        monkeypatch.setenv(
            EXPECTED_SERVER_ADDR_ENV,
            "127.0.0.1",
        )

        log = spy(_healthy_row(server_addr="::1"))

        self._expect_rejected(
            log, match="inet_server_addr"
        )

    def test_loopback_server_with_nonloopback_pin_rejected(
        self, good_env, spy, monkeypatch
    ):
        """Declaration and reality must agree."""
        monkeypatch.setenv(
            EXPECTED_SERVER_ADDR_ENV,
            "10.0.0.5",
        )

        log = spy(_healthy_row())

        self._expect_rejected(
            log,
            match=EXPECTED_SERVER_ADDR_ENV,
        )

    def test_nonlocal_client_address_rejected(
        self, good_env, spy
    ):
        log = spy(
            _healthy_row(client_addr="10.0.0.9")
        )

        self._expect_rejected(
            log, match="inet_client_addr"
        )

    # ---- database / user / owner -----------------

    def test_server_database_mismatch_rejected(
        self, good_env, spy
    ):
        log = spy(
            _healthy_row(db_name="other_test_db")
        )

        self._expect_rejected(
            log, match="current_database"
        )

    def test_server_user_mismatch_rejected(
        self, good_env, spy
    ):
        log = spy(_healthy_row(db_user="postgres"))

        self._expect_rejected(
            log, match="current_user"
        )

    def test_database_owner_mismatch_rejected(
        self, good_env, spy
    ):
        log = spy(
            _healthy_row(
                database_owner="postgres"
            )
        )

        self._expect_rejected(
            log, match="owner"
        )

    # ---- port reported by the server -------------

    def test_server_port_mismatch_rejected(
        self, good_env, spy
    ):
        log = spy(
            _healthy_row(
                server_port=55555,
                setting_port=55555,
            )
        )

        self._expect_rejected(log)

    def test_container_default_port_documented_exception(
        self, good_env, spy
    ):
        """Explicit, documented rule.

        A server reporting the default 5432 while the
        client connects through a mapped host port
        cannot prove the host port. The guard accepts
        ONLY that specific shape, and still requires the
        DATABASE_URL port, address, database, user and
        owner to match.
        """
        log = spy(
            _healthy_row(
                server_port=5432,
                setting_port=5432,
            )
        )

        identity = (
            assert_safe_local_test_database()
        )

        assert identity.port == GOOD_PORT
        assert (
            identity.server_reported_port == 5432
        )
        log.assert_no_ddl()


# =====================================================
# 2b. CONTAINER RULE (EXPLICIT, OPT-IN, FAIL-CLOSED)
# =====================================================


CONTAINER_ADDR = "172.17.0.2"
CONTAINER_GATEWAY = "172.17.0.1"


def _container_row(**overrides):
    """What PostgreSQL in a bridge-network container
    really reports when published on a loopback host
    port (verified against the local B09B container)."""
    row = _healthy_row(
        server_port=5432,
        setting_port=5432,
    )
    row["server_addr"] = CONTAINER_ADDR
    row["client_addr"] = CONTAINER_GATEWAY
    row.update(overrides)

    return row


class TestContainerAddressRule:
    """A non-loopback ``inet_server_addr()`` is accepted
    ONLY under the explicit, documented container rule.

    Locality still comes from the loopback DATABASE_URL
    host: loopback is not routable, so the connection
    cannot leave this machine. The container's own
    private address must be declared, must match, and
    the proxy hop must be visible.
    """

    def _expect_rejected(self, log, match=None):
        with pytest.raises(
            UnsafeTestDatabaseError,
            match=match,
        ):
            assert_safe_local_test_database()

        log.assert_no_create_schema()
        log.assert_no_ddl()

    # ---- rejected without explicit declaration ----

    def test_container_address_rejected_without_declaration(
        self, good_env, spy
    ):
        """Silence is never consent."""
        log = spy(_container_row())

        self._expect_rejected(
            log,
            match=EXPECTED_SERVER_ADDR_ENV,
        )

    def test_container_address_accepted_when_declared(
        self, good_env, spy, monkeypatch
    ):
        monkeypatch.setenv(
            EXPECTED_SERVER_ADDR_ENV,
            CONTAINER_ADDR,
        )

        log = spy(_container_row())

        identity = (
            assert_safe_local_test_database()
        )

        assert (
            identity.connected_server_address
            == CONTAINER_ADDR
        )
        # Locality proof stays the loopback URL host.
        assert identity.host == GOOD_HOST
        assert identity.port == GOOD_PORT

        log.assert_no_ddl()

    def test_declared_address_must_match_reality(
        self, good_env, spy, monkeypatch
    ):
        monkeypatch.setenv(
            EXPECTED_SERVER_ADDR_ENV,
            "172.17.0.9",
        )

        log = spy(_container_row())

        self._expect_rejected(
            log,
            match=EXPECTED_SERVER_ADDR_ENV,
        )

    # ---- still rejected in unsafe shapes ----------

    def test_public_address_rejected_even_when_declared(
        self, good_env, spy, monkeypatch
    ):
        """A pinned PUBLIC address is never accepted."""
        monkeypatch.setenv(
            EXPECTED_SERVER_ADDR_ENV,
            "93.184.216.34",
        )

        log = spy(
            _container_row(
                server_addr="93.184.216.34"
            )
        )

        self._expect_rejected(
            log, match="publik"
        )

    def test_nonloopback_url_host_rejected_even_when_declared(
        self, good_env, spy, monkeypatch
    ):
        """Without a loopback URL host there is no
        locality proof at all."""
        monkeypatch.setenv(
            "DATABASE_URL",
            FAKE_URL.replace(
                GOOD_HOST, "10.0.0.5"
            ),
        )
        monkeypatch.setenv(
            EXPECTED_HOST_ENV, "10.0.0.5"
        )
        monkeypatch.setenv(
            EXPECTED_SERVER_ADDR_ENV,
            CONTAINER_ADDR,
        )

        log = spy(_container_row())

        # Rejected at stage 1: expected host is not
        # loopback, so no connection is even opened.
        self._expect_rejected(log)
        log.assert_never_connected()

    def test_null_client_address_rejected(
        self, good_env, spy, monkeypatch
    ):
        """The proxy hop must be provable."""
        monkeypatch.setenv(
            EXPECTED_SERVER_ADDR_ENV,
            CONTAINER_ADDR,
        )

        log = spy(
            _container_row(client_addr=None)
        )

        self._expect_rejected(
            log, match="inet_client_addr"
        )

    def test_public_client_address_rejected(
        self, good_env, spy, monkeypatch
    ):
        monkeypatch.setenv(
            EXPECTED_SERVER_ADDR_ENV,
            CONTAINER_ADDR,
        )

        log = spy(
            _container_row(
                client_addr="93.184.216.34"
            )
        )

        self._expect_rejected(
            log, match="inet_client_addr"
        )

    def test_container_rule_still_checks_identity(
        self, good_env, spy, monkeypatch
    ):
        """The container rule relaxes ONLY the address
        shape. Database/user/owner still must match."""
        monkeypatch.setenv(
            EXPECTED_SERVER_ADDR_ENV,
            CONTAINER_ADDR,
        )

        for override, pattern in (
            (
                {"db_name": "other_test_db"},
                "current_database",
            ),
            ({"db_user": "postgres"}, "current_user"),
            (
                {"database_owner": "postgres"},
                "owner",
            ),
        ):
            log = spy(_container_row(**override))

            self._expect_rejected(
                log, match=pattern
            )

    def test_container_rule_does_not_bypass_create_guard(
        self, good_env, spy, monkeypatch
    ):
        """Even under the container rule, a failing
        guard must leave CREATE SCHEMA unreachable."""
        log = spy(_container_row())

        ownership = None

        with pytest.raises(
            UnsafeTestDatabaseError
        ):
            identity = (
                assert_safe_local_test_database()
            )
            ownership = SchemaOwnership(identity)
            ownership.create()

        assert ownership is None
        log.assert_no_create_schema()
        log.assert_no_ddl()


class TestPrivateAddressClassification:
    @pytest.mark.parametrize(
        "value",
        [
            "127.0.0.1",
            "::1",
            "10.0.0.5",
            "172.17.0.2",
            "192.168.1.10",
            "169.254.1.1",
            "fd00::1",
        ],
    )
    def test_private_or_loopback(self, value):
        assert (
            guard.is_private_address(value) is True
        )

    @pytest.mark.parametrize(
        "value",
        [
            "8.8.8.8",
            "93.184.216.34",
            "1.1.1.1",
            "2001:4860:4860::8888",
            "not-an-address",
            "",
            None,
        ],
    )
    def test_public_or_invalid(self, value):
        assert (
            guard.is_private_address(value) is False
        )


# =====================================================
# 3. TWO INDEPENDENT CONNECTIONS (DOC CLAIM)
# =====================================================


class TestTwoIndependentConnections:
    """The documentation claims identity is proven over
    two independent connections. These tests prove the
    implementation actually does that."""

    def test_two_engines_with_distinct_app_names(
        self, good_env, spy
    ):
        log = spy(_healthy_row())

        assert_safe_local_test_database()

        assert log.connections_opened == 2, (
            "Identitas harus dibuktikan oleh DUA "
            "koneksi independen, got "
            f"{log.connections_opened}"
        )

        names = log.application_names

        assert len(names) == 2
        assert names[0] != names[1], (
            "Kedua koneksi harus memakai "
            "application_name berbeda: "
            f"{names!r}"
        )
        assert (
            guard.IDENTITY_APP_NAME_A in names
        )
        assert (
            guard.IDENTITY_APP_NAME_B in names
        )

    @pytest.mark.parametrize(
        "second_override",
        [
            {"db_name": "another_test_db"},
            {"db_user": "postgres"},
            {"server_addr": "::1"},
            {"database_owner": "postgres"},
            {
                "postmaster_start_time": (
                    "2020-01-01 00:00:00+00"
                )
            },
            {"server_port": 5433},
        ],
    )
    def test_disagreeing_connections_rejected(
        self, good_env, spy, second_override
    ):
        """If the two connections do not describe the
        same server, identity is UNPROVEN."""
        log = spy(
            _healthy_row(),
            _healthy_row(**second_override),
        )

        with pytest.raises(
            UnsafeTestDatabaseError,
            match="identitas berbeda",
        ):
            assert_safe_local_test_database()

        log.assert_no_ddl()
        log.assert_no_create_schema()

    def test_identity_query_reads_server_address(
        self, good_env, spy
    ):
        log = spy(_healthy_row())

        assert_safe_local_test_database()

        assert log.statements, (
            "Guard tidak menjalankan query "
            "identitas apa pun"
        )

        for sql in log.statements:
            assert "inet_server_addr" in sql
            assert "current_database" in sql
            assert "current_user" in sql

        log.assert_no_ddl()


# =====================================================
# 4. NO DDL BEFORE THE GUARD PASSES
# =====================================================


class TestNoDdlBeforeGuardPasses:
    def test_guard_itself_never_emits_ddl(
        self, good_env, spy
    ):
        log = spy(_healthy_row())

        assert_safe_local_test_database()

        log.assert_no_ddl()
        log.assert_no_create_schema()

    @pytest.mark.parametrize(
        "broken",
        [
            {EXPECTED_HOST_ENV: None},
            {EXPECTED_HOST_ENV: "localhost"},
            {EXPECTED_DATABASE_ENV: None},
            {
                EXPECTED_DATABASE_ENV: (
                    "other_test_db"
                )
            },
            {EXPECTED_USER_ENV: "postgres"},
            {EXPECTED_PORT_ENV: "5432"},
            {"APP_ENV": None},
            {TEST_FLAG_NAME: None},
        ],
    )
    def test_create_schema_unreachable_when_guard_fails(
        self,
        good_env,
        spy,
        monkeypatch,
        broken,
    ):
        """The canonical no-DDL-before-guard proof.

        The caller does exactly what the real test
        modules do: guard first, then create the schema.
        Because the guard raises, ``create()`` is never
        reached and no CREATE SCHEMA is recorded.
        """
        log = spy(_healthy_row())

        for key, value in broken.items():
            if value is None:
                monkeypatch.delenv(
                    key, raising=False
                )
            else:
                monkeypatch.setenv(key, value)

        ownership = None

        with pytest.raises(
            UnsafeTestDatabaseError
        ):
            identity = (
                assert_safe_local_test_database()
            )

            # Unreachable on purpose.
            ownership = SchemaOwnership(identity)
            ownership.create()

        assert ownership is None
        log.assert_no_create_schema()
        log.assert_no_ddl()

    def test_server_identity_failure_blocks_create(
        self, good_env, spy
    ):
        log = spy(
            _healthy_row(server_addr="10.0.0.5")
        )

        with pytest.raises(
            UnsafeTestDatabaseError
        ):
            identity = (
                assert_safe_local_test_database()
            )
            SchemaOwnership(identity).create()

        log.assert_no_create_schema()
        log.assert_no_ddl()

    def test_create_refused_for_production_database(
        self, good_env, spy
    ):
        """Even with a verified identity object, a
        production-looking database name still blocks
        the DDL."""
        log = spy(_healthy_row())

        identity = (
            assert_safe_local_test_database()
        )

        poisoned = SafeTestIdentity(
            **{
                **identity.__dict__,
                "database": "viralinmas_prod",
            }
        )

        ownership = SchemaOwnership(poisoned)

        with pytest.raises(
            UnsafeTestDatabaseError
        ):
            ownership.create()

        log.assert_no_create_schema()
        assert ownership.created is False


# =====================================================
# 5. SCHEMA OWNERSHIP HARDENING
# =====================================================


@pytest.fixture
def owned(good_env, spy):
    log = spy(_healthy_row())

    identity = assert_safe_local_test_database()

    return SchemaOwnership(identity), log


class TestSchemaOwnership:
    def test_name_is_unique_and_pid_scoped(
        self, owned
    ):
        import os

        ownership, _ = owned

        name = ownership.create()

        assert name.startswith(
            guard.SCHEMA_PREFIX
        )
        assert f"_{os.getpid()}_" in name
        assert re.match(
            f"^{guard.SCHEMA_PREFIX}"
            r"_[0-9]+_[0-9a-f]{32}$",
            name,
        )

    def test_second_create_on_same_owner_refused(
        self, owned
    ):
        ownership, log = owned

        first = ownership.create()

        with pytest.raises(
            UnsafeSchemaNameError
        ):
            ownership.create()

        creates = [
            sql
            for sql in log.statements
            if "create schema" in sql.lower()
        ]

        assert len(creates) == 1, (
            "create() kedua tetap mengeksekusi "
            f"DDL: {creates!r}"
        )
        assert ownership.name == first
        assert ownership.create_count == 1

    def test_second_create_refused_even_after_drop(
        self, owned
    ):
        ownership, log = owned

        ownership.create()

        assert ownership.drop() is True

        with pytest.raises(
            UnsafeSchemaNameError
        ):
            ownership.create()

        creates = [
            sql
            for sql in log.statements
            if "create schema" in sql.lower()
        ]

        assert len(creates) == 1

    def test_drop_clears_ownership_state(
        self, owned
    ):
        ownership, _ = owned

        name = ownership.create()

        assert ownership.created is True

        assert ownership.drop() is True

        assert ownership.created is False
        assert ownership.dropped_name == name

        with pytest.raises(
            UnsafeSchemaNameError
        ):
            ownership.name

    def test_second_drop_does_not_report_success(
        self, owned
    ):
        ownership, log = owned

        ownership.create()

        assert ownership.drop() is True
        assert ownership.drop() is False
        assert ownership.drop() is False

        drops = [
            sql
            for sql in log.statements
            if "drop schema" in sql.lower()
        ]

        assert len(drops) == 1, (
            "DROP kedua tetap mengeksekusi DDL: "
            f"{drops!r}"
        )

    def test_drop_without_create_is_false(
        self, owned
    ):
        ownership, log = owned

        assert ownership.drop() is False

        log.assert_no_ddl()

    def test_exists_false_after_drop(self, owned):
        ownership, _ = owned

        ownership.create()

        assert ownership.exists() is True

        ownership.drop()

        assert ownership.exists() is False

    def test_foreign_schema_name_never_dropped(
        self, owned
    ):
        ownership, log = owned

        ownership.create()

        with pytest.raises(
            UnsafeSchemaNameError
        ):
            ownership._assert_owned_name(
                "public"
            )

        with pytest.raises(
            UnsafeSchemaNameError
        ):
            ownership._assert_owned_name(
                f"{guard.SCHEMA_PREFIX}_1_"
                + "0" * 32
            )

        drops = [
            sql
            for sql in log.statements
            if "drop schema" in sql.lower()
        ]

        assert drops == []


# =====================================================
# 6. REPORT NEVER LEAKS THE PASSWORD
# =====================================================


class TestIdentityReport:
    def test_report_redacts_password(
        self, good_env, spy
    ):
        spy(_healthy_row())

        identity = (
            assert_safe_local_test_database()
        )

        report = guard.render_identity_report(
            identity
        )

        assert (
            "local-test-only" not in report
        )
        assert "REDACTED" in report

    def test_report_contains_required_fields(
        self, good_env, spy
    ):
        spy(_healthy_row())

        identity = (
            assert_safe_local_test_database()
        )

        report = guard.render_identity_report(
            identity
        )

        for expected in (
            GOOD_HOST,
            str(GOOD_PORT),
            GOOD_DATABASE,
            GOOD_USER,
            "test",
            guard.SCHEMA_PREFIX,
        ):
            assert expected in report, expected

        assert "server address" in report
        assert "expected host" in report


# =====================================================
# 7. MIGRATION SEARCH_PATH FAIL-CLOSED (NO SERVER)
# =====================================================
#
# Blocker B09B #4: a DATABASE_URL connection option
# such as ``?options=-csearch_path%3Dpublic`` is sent on
# every connect and OVERRIDES PGOPTIONS, so it can send
# Alembic DDL to public. These tests prove the guard
# rejects every such URL BEFORE any migration DDL, and
# that the effective schema must be the owned schema.


OWNED_SCHEMA = (
    f"{guard.SCHEMA_PREFIX}_12345_"
    + "a" * 32
)

OTHER_SCHEMA = (
    f"{guard.SCHEMA_PREFIX}_67890_"
    + "b" * 32
)

SAFE_URL = (
    "postgresql+psycopg://"
    f"{GOOD_USER}:local-test-only@"
    f"{GOOD_HOST}:{GOOD_PORT}/{GOOD_DATABASE}"
)


class TestMigrationSearchPathUrlRejection:
    @pytest.mark.parametrize(
        "query",
        [
            "?options=-csearch_path%3Dpublic",
            "?options=-csearch_path=public",
            "?options=-csearch_path%3D"
            + OTHER_SCHEMA,
            "?OPTIONS=-csearch_path%3Dpublic",
            "?search_path=public",
            "?search_path=" + OTHER_SCHEMA,
            "?options=-c%20search_path%3Dpublic",
            "?options=-csearch_path%3Dpublic"
            "&application_name=x",
            "?application_name=x"
            "&options=-csearch_path%3Dpublic",
        ],
    )
    def test_url_with_search_path_options_rejected(
        self, query
    ):
        with pytest.raises(
            UnsafeMigrationSearchPathError
        ):
            assert_url_has_no_search_path_options(
                SAFE_URL + query
            )

    @pytest.mark.parametrize(
        "query",
        [
            "?application_name=b09b",
            "?connect_timeout=10",
            "?sslmode=disable",
            "",
        ],
    )
    def test_safe_url_accepted(self, query):
        assert_url_has_no_search_path_options(
            SAFE_URL + query
        )

    def test_forbidden_names_are_exactly_options_and_search_path(
        self,
    ):
        assert FORBIDDEN_URL_PARAMETER_NAMES == {
            "options",
            "search_path",
        }

    @pytest.mark.parametrize(
        "options,expected",
        [
            ("-csearch_path=public", True),
            ("-c search_path=public", True),
            (
                "-csearch_path=" + OWNED_SCHEMA,
                True,
            ),
            (
                "-c statement_timeout=5000 "
                "-csearch_path=public",
                True,
            ),
            (
                "-c statement_timeout=5000",
                False,
            ),
            ("", False),
        ],
    )
    def test_options_sets_search_path(
        self, options, expected
    ):
        assert (
            options_sets_search_path(options)
            is expected
        )


class TestMigrationPinnedUrl:
    def test_build_pins_owned_schema(self):
        pinned = build_migration_connection_url(
            SAFE_URL,
            owned_schema=OWNED_SCHEMA,
        )

        assert "options=" in pinned
        assert OWNED_SCHEMA in pinned
        assert PUBLIC_SCHEMA_NAME not in pinned

    def test_build_refuses_public_owned_schema(
        self,
    ):
        with pytest.raises(
            UnsafeMigrationSearchPathError
        ):
            build_migration_connection_url(
                SAFE_URL,
                owned_schema="public",
            )

    def test_build_refuses_empty_owned_schema(
        self,
    ):
        with pytest.raises(
            UnsafeMigrationSearchPathError
        ):
            build_migration_connection_url(
                SAFE_URL,
                owned_schema="",
            )

    def test_build_rejects_dangerous_input_url(
        self,
    ):
        with pytest.raises(
            UnsafeMigrationSearchPathError
        ):
            build_migration_connection_url(
                SAFE_URL
                + "?options=-csearch_path%3Dpublic",
                owned_schema=OWNED_SCHEMA,
            )


class TestMigrationEffectiveSchemaCheck:
    def test_owned_effective_schema_passes(self):
        check_migration_search_path(
            SAFE_URL,
            owned_schema=OWNED_SCHEMA,
            effective_search_path=OWNED_SCHEMA,
            effective_current_schema=OWNED_SCHEMA,
        )

    def test_public_in_search_path_rejected(self):
        with pytest.raises(
            UnsafeMigrationSearchPathError
        ):
            check_migration_search_path(
                SAFE_URL,
                owned_schema=OWNED_SCHEMA,
                effective_search_path=(
                    f"{OWNED_SCHEMA}, public"
                ),
                effective_current_schema=(
                    OWNED_SCHEMA
                ),
            )

    def test_public_as_first_entry_rejected(self):
        with pytest.raises(
            UnsafeMigrationSearchPathError
        ):
            check_migration_search_path(
                SAFE_URL,
                owned_schema=OWNED_SCHEMA,
                effective_search_path="public",
                effective_current_schema="public",
            )

    def test_owned_not_first_rejected(self):
        with pytest.raises(
            UnsafeMigrationSearchPathError
        ):
            check_migration_search_path(
                SAFE_URL,
                owned_schema=OWNED_SCHEMA,
                effective_search_path=(
                    f"{OTHER_SCHEMA}, "
                    f"{OWNED_SCHEMA}"
                ),
                effective_current_schema=(
                    OTHER_SCHEMA
                ),
            )

    def test_current_schema_mismatch_rejected(self):
        with pytest.raises(
            UnsafeMigrationSearchPathError
        ):
            check_migration_search_path(
                SAFE_URL,
                owned_schema=OWNED_SCHEMA,
                effective_search_path=OWNED_SCHEMA,
                effective_current_schema=(
                    OTHER_SCHEMA
                ),
            )

    def test_empty_search_path_rejected(self):
        with pytest.raises(
            UnsafeMigrationSearchPathError
        ):
            check_migration_search_path(
                SAFE_URL,
                owned_schema=OWNED_SCHEMA,
                effective_search_path="",
                effective_current_schema=(
                    OWNED_SCHEMA
                ),
            )

    def test_dangerous_url_rejected_even_if_path_ok(
        self,
    ):
        """The URL is re-checked inside the proof, so a
        caller cannot forget the stage-1 inspection."""
        with pytest.raises(
            UnsafeMigrationSearchPathError
        ):
            check_migration_search_path(
                SAFE_URL
                + "?options=-csearch_path%3Dpublic",
                owned_schema=OWNED_SCHEMA,
                effective_search_path=OWNED_SCHEMA,
                effective_current_schema=(
                    OWNED_SCHEMA
                ),
            )

    def test_quoted_path_search_path_accepted(self):
        """A PATH search_path renders with quotes; the
        check must normalize them."""
        check_migration_search_path(
            SAFE_URL,
            owned_schema=OWNED_SCHEMA,
            effective_search_path=(
                f'"{OWNED_SCHEMA}"'
            ),
            effective_current_schema=(
                OWNED_SCHEMA
            ),
        )


# =====================================================
# 8. ALEMBIC EXTERNAL CONNECTION (BLOCKER B09B #5)
# =====================================================
#
# These tests need NO PostgreSQL server. They load the REAL
# ``migrations/env.py`` inside a real Alembic
# ``EnvironmentContext`` (exactly how Alembic loads it),
# then drive ``run_migrations_online()`` with the engine
# factory replaced by a spy. That proves the additive
# external-connection behavior:
#
#   * no ``config.attributes["connection"]`` -> the URL
#     fallback (``engine_from_config``) path runs, i.e.
#     existing production behavior is preserved;
#   * a supplied ``Connection`` -> THAT object is used, no
#     engine is created, and env.py does NOT close it;
#   * a supplied value that is not an open connection fails
#     closed instead of reaching Alembic;
#   * the consumed connection is RECORDED on
#     ``config.attributes`` so a caller can prove identity;
#   * cleanup after a failing migration works and the
#     caller keeps ownership;
#   * the optional ``transactional_ddl`` /
#     ``transaction_per_migration`` attributes are honored,
#     and absent by default.
#
# ``env.py`` reads ``context.config`` at import time, so it
# can only be loaded while an ``EnvironmentContext`` is
# active. ``_load_env_module`` below does exactly that.

CONSUMED_CONNECTIONS_ATTRIBUTE = (
    "b09b_consumed_connections"
)

BACKEND_DIR = (
    Path(__file__).resolve().parent.parent
)

# The real ``alembic.context`` module. It is a module level
# proxy: Alembic installs/uninstalls the live
# EnvironmentContext's functions on it while a command runs.
# ``env.py`` imports it as ``from alembic import context``.
import alembic.context as alembic_context  # noqa: E402


class FakeBoundConnection:
    """Minimal stand-in for a SQLAlchemy Connection.

    Enough for env.py's ``in_transaction`` check, for
    ``context.configure(connection=...)`` and for
    ``context.begin_transaction()``. It lets the test
    observe clearly whether env.py closed it, and every
    statement it is asked to run.
    """

    def __init__(self, name="fake"):
        self.name = name
        self.closed = False
        self.close_calls = 0
        self.executed: list[str] = []

    def in_transaction(self) -> bool:
        return not self.closed

    def execute(self, clause, params=None):
        self.executed.append(str(clause))

        class _Result:
            def scalar(self_inner):
                return 1

            def __iter__(self_inner):
                return iter(())

        return _Result()

    def close(self):
        self.closed = True
        self.close_calls += 1


def _load_env_module(config, monkeypatch):
    """Load the REAL ``migrations/env.py`` like Alembic does.

    env.py runs ``run_migrations_online()`` at import time,
    which would open a REAL engine and touch a database. To
    keep this a pure unit test:

    * ``config.attributes["connection"]`` is pre-set to a
      connection stand-in, so env.py takes the
      external-connection branch instead of building an
      engine; and
    * ``context`` is replaced by a spy so nothing is
      configured or executed during import.

    The spy is removed again right after import, so each
    test still drives the module's real functions against a
    context it controls.
    """
    from alembic.runtime.environment import (
        EnvironmentContext,
    )
    from alembic.script import ScriptDirectory
    from alembic.util import load_python_file

    script = ScriptDirectory.from_config(config)

    environment = EnvironmentContext(
        config,
        script,
        fn=lambda rev, ctx: [],
        as_sql=False,
        destination_rev="head",
    )

    environment.__enter__()

    real_context = _IMPORT_TIME_CONTEXT

    try:
        # Make the import-time run_migrations_online() a
        # no-op: it must not build an engine or connect.
        monkeypatch.setattr(
            alembic_context,
            "configure",
            real_context.configure,
        )
        monkeypatch.setattr(
            alembic_context,
            "begin_transaction",
            real_context.begin_transaction,
        )
        monkeypatch.setattr(
            alembic_context,
            "run_migrations",
            real_context.run_migrations,
        )
        monkeypatch.setattr(
            alembic_context,
            "is_offline_mode",
            lambda: False,
        )

        module = load_python_file(
            str(BACKEND_DIR / "migrations"),
            "env.py",
        )

    except BaseException:
        environment.__exit__(None, None, None)
        raise

    return module, environment


class _ImportTimeContext:
    """No-op ``alembic.context`` used while env.py imports."""

    def configure(self, **kwargs):
        return None

    def begin_transaction(self):
        from contextlib import nullcontext

        return nullcontext()

    def run_migrations(self, **kwargs):
        return None


_IMPORT_TIME_CONTEXT = _ImportTimeContext()


@pytest.fixture
def env_module(monkeypatch):
    """The real env.py, loaded inside an Alembic context.

    Yields ``(module, config)``; the Alembic environment
    context is torn down afterwards so the module level
    ``alembic.context`` proxy is removed again.
    """
    from alembic.config import Config

    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option(
        "script_location",
        str(BACKEND_DIR / "migrations"),
    )
    config.set_main_option(
        "sqlalchemy.url",
        "postgresql+psycopg://guard:guard@127.0.0.1:1/guard",
    )

    # env.py runs run_migrations_online() at import time.
    # Pre-seed a supplied connection so it never builds an
    # engine; the import-time context spy makes the rest a
    # no-op.
    import_connection = FakeBoundConnection(
        name="import-time"
    )
    config.attributes["connection"] = import_connection

    module, environment = _load_env_module(
        config, monkeypatch
    )

    # The import-time branch consumed ``import_connection``
    # and recorded it. Clear the record so each test starts
    # from a clean slate.
    consumed = config.attributes.setdefault(
        CONSUMED_CONNECTIONS_ATTRIBUTE,
        [],
    )
    consumed.clear()

    try:
        yield module, config

    finally:
        environment.__exit__(None, None, None)


class TestAlembicEnvExternalConnection:
    """env.py external-connection support, no server."""

    def test_no_supplied_connection_uses_url_fallback(
        self, env_module, monkeypatch
    ):
        """Additive: without a supplied connection the normal
        ``engine_from_config`` path runs, exactly as before."""
        module, config = env_module

        created: list[dict] = []
        used: list[object] = []

        class FakeConnection:
            def __enter__(self_inner):
                return self_inner

            def __exit__(self_inner, *exc):
                return False

        def fake_engine_from_config(
            section, prefix=None, poolclass=None
        ):
            created.append(
                {
                    "prefix": prefix,
                    "poolclass": poolclass,
                }
            )

            class FakeEngine:
                def connect(self_inner):
                    return FakeConnection()

            return FakeEngine()

        def fake_run(connection):
            used.append(connection)

        monkeypatch.setattr(
            module,
            "engine_from_config",
            fake_engine_from_config,
        )
        monkeypatch.setattr(
            module,
            "run_migrations_with_connection",
            fake_run,
        )

        # Simulate "no external connection supplied".
        config.attributes.pop("connection", None)

        module.run_migrations_online()

        assert created, (
            "env.py tidak memakai engine_from_config "
            "untuk jalur fallback"
        )
        assert created[0]["prefix"] == "sqlalchemy."
        assert used and isinstance(
            used[0], FakeConnection
        )
        assert (
            config.attributes.get(
                CONSUMED_CONNECTIONS_ATTRIBUTE
            )
            == []
        ), (
            "env.py mencatat connection padahal tidak ada "
            "yang diserahkan"
        )

    def test_supplied_connection_is_used_without_engine(
        self, env_module, monkeypatch
    ):
        """A supplied connection is used verbatim: no engine
        is created and the object is the one configured."""
        module, config = env_module

        connection = FakeBoundConnection()
        used: list[object] = []

        def fail_engine_from_config(*args, **kwargs):
            raise AssertionError(
                "engine_from_config dipanggil padahal "
                "connection eksternal sudah diserahkan"
            )

        def fake_run(used_connection):
            used.append(used_connection)

        monkeypatch.setattr(
            module,
            "engine_from_config",
            fail_engine_from_config,
        )
        monkeypatch.setattr(
            module,
            "run_migrations_with_connection",
            fake_run,
        )

        config.attributes["connection"] = connection

        module.run_migrations_online()

        assert used == [connection]
        assert connection.closed is False, (
            "env.py menutup connection milik caller"
        )
        assert config.attributes[
            CONSUMED_CONNECTIONS_ATTRIBUTE
        ] == [connection], (
            "env.py tidak mencatat connection yang "
            "dikonsumsinya pada config.attributes"
        )
    def test_non_connection_value_refused(
        self, env_module
    ):
        """A value that is not an open connection fails
        closed instead of being handed to Alembic."""
        module, config = env_module

        class NotAConnection:
            in_transaction = False

        config.attributes["connection"] = (
            NotAConnection()
        )

        with pytest.raises(TypeError):
            module.run_migrations_online()

    def test_supplied_connection_survives_failed_migration(
        self, env_module, monkeypatch
    ):
        """Cleanup after a failing migration: Alembic raises,
        but the caller keeps its connection open."""
        module, config = env_module

        connection = FakeBoundConnection()

        def failing_engine_from_config(
            *args, **kwargs
        ):
            raise AssertionError(
                "engine pengganti dibuat"
            )

        def boom(used_connection):
            assert used_connection is connection
            raise RuntimeError("migration failed")

        monkeypatch.setattr(
            module,
            "engine_from_config",
            failing_engine_from_config,
        )
        monkeypatch.setattr(
            module,
            "run_migrations_with_connection",
            boom,
        )

        config.attributes["connection"] = connection

        with pytest.raises(RuntimeError):
            module.run_migrations_online()

        assert connection.closed is False
        assert connection.close_calls == 0
        assert config.attributes[
            CONSUMED_CONNECTIONS_ATTRIBUTE
        ] == [connection]

    def test_rehearsal_options_are_optional_and_honored(
        self, env_module, monkeypatch
    ):
        """``transactional_ddl`` / ``transaction_per_migration``
        are passed to ``context.configure`` only when the
        caller sets them, and they never enter env.py's code.

        The real context is stubbed so this stays a pure unit
        test: what matters is which keyword arguments env.py
        forwards.
        """
        module, config = env_module

        connection = FakeBoundConnection()
        seen: list[dict] = []

        class SpyContext:
            def configure(self_inner, **kwargs):
                seen.append(kwargs)

            def begin_transaction(self_inner):
                from contextlib import (
                    nullcontext,
                )

                return nullcontext()

            def run_migrations(self_inner):
                return None

        monkeypatch.setattr(
            module, "context", SpyContext()
        )

        # Default: no rehearsal attributes at all.
        config.attributes["connection"] = connection

        module.run_migrations_online()

        assert len(seen) == 1
        assert (
            "transactional_ddl" not in seen[0]
        )
        assert (
            "transaction_per_migration"
            not in seen[0]
        )
        assert seen[0]["connection"] is connection
        assert (
            seen[0]["target_metadata"]
            is module.target_metadata
        )
        assert seen[0]["compare_type"] is True

        # Opt-in: both overrides are forwarded verbatim.
        config.attributes["transactional_ddl"] = False
        config.attributes[
            "transaction_per_migration"
        ] = True

        module.run_migrations_online()

        assert seen[1]["transactional_ddl"] is False
        assert (
            seen[1]["transaction_per_migration"]
            is True
        )

# =====================================================
# 9. SAME-CONNECTION PROOF FAILS CLOSED
# =====================================================


from b09b_postgres_guard import (  # noqa: E402
    ConnectionIdentity,
    verify_same_connection,
)


def _identity(
    *,
    pid=4242,
    connection=None,
    schema=OWNED_SCHEMA,
):
    obj = object() if connection is None else connection

    return ConnectionIdentity(
        backend_pid=pid,
        connection=obj,
        object_id=id(obj),
        transaction_branch=1,
        search_path=schema,
        current_schema=schema,
    )


class TestSameConnectionProofFailsClosed:
    """The identity proof must FAIL when Alembic used a
    different connection, not merely compare URLs."""

    def test_identical_identity_is_accepted(self):
        real = object()

        verified = _identity(connection=real)

        proof = verify_same_connection(
            verified,
            verified,
            supplied_by_caller=True,
            env_registry=[real],
        )

        assert proof.consumed_by_env is True
        assert proof.env_registry_size == 1
        assert proof.env_registry_object_ids == (
            verified.object_id,
        )

    def test_different_object_is_rejected(self):
        verified = _identity(connection=object())
        observed = _identity(connection=object())

        with pytest.raises(
            UnsafeMigrationSearchPathError,
            match="Koneksi yang dijalankan DDL",
        ):
            verify_same_connection(
                verified,
                observed,
                supplied_by_caller=True,
            )

    def test_different_backend_pid_is_rejected(self):
        real = object()

        verified = _identity(
            pid=1111, connection=real
        )
        observed = _identity(
            pid=2222, connection=real
        )

        with pytest.raises(
            UnsafeMigrationSearchPathError,
            match="backend pid",
        ):
            verify_same_connection(
                verified,
                observed,
                supplied_by_caller=True,
            )

    def test_changed_effective_schema_is_rejected(self):
        real = object()

        verified = _identity(
            connection=real,
            schema=OWNED_SCHEMA,
        )
        observed = _identity(
            connection=real,
            schema=OTHER_SCHEMA,
        )

        with pytest.raises(
            UnsafeMigrationSearchPathError
        ):
            verify_same_connection(
                verified,
                observed,
                supplied_by_caller=True,
            )

    def test_missing_from_env_registry_is_rejected(self):
        """env.py did not consume the verified object."""
        real_verified = object()
        other = object()

        verified = _identity(
            connection=real_verified
        )

        with pytest.raises(
            UnsafeMigrationSearchPathError,
            match="env.py",
        ):
            verify_same_connection(
                verified,
                verified,
                supplied_by_caller=True,
                env_registry=[other],
            )

    def test_ddl_connection_mismatch_is_rejected(self):
        """The connection the DDL actually used is checked
        when the caller can observe it."""
        real = object()

        verified = _identity(connection=real)

        with pytest.raises(
            UnsafeMigrationSearchPathError,
            match="mengeksekusi DDL lewat connection lain",
        ):
            verify_same_connection(
                verified,
                verified,
                supplied_by_caller=True,
                ddl_connection=object(),
            )

    def test_unsupplied_connection_is_rejected(self):
        """Proving identity requires that the connection was
        actually supplied through config.attributes."""
        verified = _identity()

        with pytest.raises(
            UnsafeMigrationSearchPathError,
            match="attributes",
        ):
            verify_same_connection(
                verified,
                verified,
                supplied_by_caller=False,
            )


class TestSchemaIdentifierSafety:
    """The rehearsal interpolates a schema identifier into
    SQL, so it must be validated first."""

    @pytest.mark.parametrize(
        "schema",
        [
            "public",
            "",
            "b09b; DROP TABLE x",
            'evil"name',
            "1starts_with_digit",
            "with space",
            "with-hyphen",
            "x'); DROP SCHEMA public; --",
        ],
    )
    def test_unsafe_identifier_rejected(self, schema):
        with pytest.raises(
            guard.UnsafeSchemaNameError
        ):
            guard.assert_owned_schema_identifier(
                schema
            )

    def test_safe_identifier_quoted(self):
        assert (
            guard.quote_schema_identifier(
                OWNED_SCHEMA
            )
            == f'"{OWNED_SCHEMA}"'
        )
        assert (
            guard.quote_schema_literal(
                OWNED_SCHEMA
            )
            == f"'{OWNED_SCHEMA}'"
        )

    def test_public_is_never_a_valid_rehearsal_schema(
        self,
    ):
        with pytest.raises(
            guard.UnsafeSchemaNameError
        ):
            guard.quote_schema_identifier("public")
