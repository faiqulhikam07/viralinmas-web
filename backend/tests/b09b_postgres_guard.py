"""Fail-closed safety guard for B09B PostgreSQL tests.

B09B PostgreSQL tests create and drop schemas. That is
DESTRUCTIVE work, so every test module that uses this
helper must prove, before any DDL runs, that it is
connected to a dedicated LOCAL test database.

Nothing here is optional and nothing here can be
weakened from the test modules: the guard either
returns a verified, explicitly enumerated identity, or
it raises ``UnsafeTestDatabaseError``.

Guard stages
------------

Stage 1 - environment gates (NO database connection is
opened in this stage; every failure here happens before
any socket is created):

    APP_ENV=test
    B09B_POSTGRES_TEST=1
    postgresql+psycopg driver
    B09B_POSTGRES_TEST_HOST      (mandatory)
    B09B_POSTGRES_TEST_DATABASE  (mandatory)
    B09B_POSTGRES_TEST_USER      (mandatory)
    B09B_POSTGRES_TEST_PORT      (mandatory)

    The expected host must match the DATABASE_URL host
    EXACTLY after normalization (case, whitespace and
    IPv6 brackets only). ``localhost`` and ``127.0.0.1``
    are NOT treated as interchangeable here: the
    operator must state the host that DATABASE_URL
    actually uses. Only loopback hosts are accepted.

    Expected database/user/port must also match
    DATABASE_URL exactly, and the database name must
    look like a test database and must not look like a
    production/staging/live database.

Stage 2 - connected server identity, proven by the
server itself over TWO INDEPENDENT CONNECTIONS (each
one with a distinct ``application_name``):

    current_database()
    current_user
    inet_server_addr()   <- the address the client is
                            actually connected to
    inet_client_addr()
    inet_server_port()
    current_setting('port')
    pg_postmaster_start_time()
    database owner

    Both connections must report an IDENTICAL identity
    tuple. Any difference fails closed.

    ``inet_server_addr()`` is the authoritative proof of
    WHERE the connection landed:

    * TCP to a directly reachable local server: the
      value must be a loopback address. When the
      expected host is an IP literal (``127.0.0.1`` /
      ``::1``) the address must equal that literal. When
      the expected host is ``localhost`` either loopback
      address is accepted because name resolution may
      pick IPv4 or IPv6.
    * TCP to a CONTAINER behind a loopback port mapping:
      the server reports its own PRIVATE container
      address (for example ``172.17.0.2``), never
      loopback. This is accepted ONLY under the explicit
      container rule below.
    * NULL (Unix-domain socket, or address unreadable):
      the connected address CANNOT be proven, so B09B
      REJECTS it. B09B requires TCP. This is deliberate:
      a setup that cannot prove its address is treated
      as unsafe, not as safe-by-default.
    * any PUBLIC/global address: rejected unconditionally.

Container rule (explicit, opt-in, fail-closed)
----------------------------------------------
A non-loopback ``inet_server_addr()`` is accepted only
when ALL of the following hold. Any missing condition
rejects.

1. ``DATABASE_URL`` host is loopback. This is the actual
   locality proof: loopback is not routable, so a
   connection to ``127.0.0.1`` / ``::1`` cannot leave
   this machine. Whatever accepted it (a local server or
   a local port-forwarding proxy such as
   ``docker-proxy``) runs HERE.
2. The operator explicitly declares the address in
   ``B09B_POSTGRES_TEST_SERVER_ADDR`` and it equals the
   address the server reports. Silence is never consent.
3. The reported address is a PRIVATE address. Public /
   global addresses are refused even when pinned.
4. ``inet_client_addr()`` is present and is also a
   private address, which is the proxy hop. A NULL
   client address means the hop cannot be shown, so it
   is refused.

Stage 3 - known or suspicious production database names
are rejected outright.

Stage 4 - only after stages 1-3 pass may a caller
create a schema. ``SchemaOwnership.create()`` is the
only DDL entry point in this module.

Container caveat (explicit, not silent)
---------------------------------------
PostgreSQL behind a port mapping reports its INTERNAL
port through ``inet_server_port()`` and
``current_setting('port')``. The guard therefore only
requires the server-reported port to equal
``B09B_POSTGRES_TEST_PORT`` when the server does not
report the default 5432; the DATABASE_URL port is
ALWAYS required to equal the expected port. The
connected address, database, user and database owner are
always required to match regardless of containerization.

Schema isolation
----------------
The schema name is unique per test process/run
(``<prefix>_<pid>_<uuid4 hex>``). Only the exact schema
this run created is ever dropped, and only if it still
belongs to this run. Two parallel test processes
therefore cannot delete each other's schemas.

A single ``SchemaOwnership`` instance may create exactly
one schema. ``drop()`` clears the ownership state, so a
second ``drop()`` reports ``False`` instead of claiming
another success.
"""

from __future__ import annotations

import ipaddress
import os
import re
import uuid

from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any
from urllib.parse import (
    parse_qs,
    parse_qsl,
    quote,
    urlencode,
    urlsplit,
    urlunsplit,
)

from sqlalchemy import (
    create_engine,
    text,
)
from sqlalchemy.engine import (
    URL,
    make_url,
)

# =====================================================
# CONSTANTS
# =====================================================

TEST_ENV_VALUE = "test"

TEST_FLAG_NAME = "B09B_POSTGRES_TEST"

REQUIRED_DRIVER = "postgresql+psycopg"

# Mandatory expected-identity environment variables.
EXPECTED_HOST_ENV = "B09B_POSTGRES_TEST_HOST"
EXPECTED_DATABASE_ENV = "B09B_POSTGRES_TEST_DATABASE"
EXPECTED_USER_ENV = "B09B_POSTGRES_TEST_USER"
EXPECTED_PORT_ENV = "B09B_POSTGRES_TEST_PORT"

# Optional explicit pin for inet_server_addr().
EXPECTED_SERVER_ADDR_ENV = (
    "B09B_POSTGRES_TEST_SERVER_ADDR"
)

# Literal loopback addresses.
LOOPBACK_ADDRESSES = frozenset(
    {
        "127.0.0.1",
        "::1",
    }
)

# Loopback host NAMES (resolved by the client).
LOOPBACK_HOST_NAMES = frozenset(
    {
        "localhost",
    }
)

# Hosts that are unquestionably the local machine.
LOOPBACK_HOSTS = (
    LOOPBACK_ADDRESSES | LOOPBACK_HOST_NAMES
)

# Owned schema name format. Anything that does not
# match is never dropped by this helper.
SCHEMA_PREFIX = "b09b_test"

# Database names that must never be touched, even if
# the operator asks for them.
PRODUCTION_DATABASE_NAMES = frozenset(
    {
        "viralinmas",
        "viralinmas_production",
        "viralinmas_prod",
        "viralinmas_staging",
        "production",
        "prod",
        "app",
        "appdb",
        "main",
        "maindb",
        "postgres",
        "template0",
        "template1",
    }
)

# Fragments that make a database name look production
# related.
PRODUCTION_NAME_FRAGMENTS = (
    "prod",
    "production",
    "live",
    "staging",
    "master",
)

# Database name must look like a test database.
REQUIRED_DATABASE_FRAGMENTS = (
    "test",
    "ci",
)

# Application names used by the two independent
# identity connections.
IDENTITY_APP_NAME_A = "b09b-guard-identity-a"
IDENTITY_APP_NAME_B = "b09b-guard-identity-b"

# Fields both identity connections must agree on.
IDENTITY_COMPARISON_KEYS = (
    "db_name",
    "db_user",
    "server_addr",
    "server_port",
    "setting_port",
    "postmaster_start_time",
    "database_owner",
)

IDENTITY_QUERY = (
    "SELECT "
    "current_database() AS db_name, "
    "current_user AS db_user, "
    "inet_server_addr()::text AS server_addr, "
    "inet_client_addr()::text AS client_addr, "
    "inet_server_port() AS server_port, "
    "current_setting('port') AS setting_port, "
    "pg_postmaster_start_time()::text "
    "AS postmaster_start_time, "
    "("
    "SELECT pg_get_userbyid(datdba) "
    "FROM pg_database "
    "WHERE datname = current_database()"
    ") AS database_owner"
)


# =====================================================
# ERRORS
# =====================================================


class UnsafeTestDatabaseError(RuntimeError):
    """Raised when the PostgreSQL identity is not an
    unquestionably local, dedicated test database."""


class UnsafeSchemaNameError(RuntimeError):
    """Raised when a schema name is not owned by this
    test run."""


class UnsafeMigrationSearchPathError(RuntimeError):
    """Raised when the migration rehearsal cannot PROVE
    that Alembic DDL will land in the disposable schema
    owned by this run.

    This is the fail-closed error for Blocker B09B #4. A
    ``DATABASE_URL`` connection option such as
    ``?options=-csearch_path%3Dpublic`` is sent by the
    client on every connect and OVERRIDES the
    ``PGOPTIONS`` environment variable, so it can
    silently redirect Alembic DDL onto ``public``. When
    anything about the URL or the effective search_path
    is not provably confined to the owned schema, the
    rehearsal refuses to run any migration DDL.
    """


# =====================================================
# ENVIRONMENT HELPERS
# =====================================================


def read_int_env(
    name: str,
    *,
    required: bool = True,
) -> int | None:
    raw = os.getenv(name)

    if raw is None or not raw.strip():
        if required:
            raise UnsafeTestDatabaseError(
                f"{name} wajib diisi eksplisit: "
                "port PostgreSQL test harus "
                "dinyatakan, bukan diasumsikan."
            )

        return None

    try:
        return int(raw.strip())

    except ValueError as exc:
        raise UnsafeTestDatabaseError(
            f"{name} harus berupa integer, "
            f"got {raw!r}."
        ) from exc


def read_str_env(
    name: str,
    *,
    required: bool = True,
) -> str | None:
    raw = os.getenv(name)

    if raw is None or not raw.strip():
        if required:
            raise UnsafeTestDatabaseError(
                f"{name} wajib diisi eksplisit: "
                "identitas database test harus "
                "dinyatakan, bukan diasumsikan."
            )

        return None

    return raw.strip()


# =====================================================
# HOST / ADDRESS NORMALIZATION
# =====================================================


def normalize_host(value: str | None) -> str:
    """Normalize a host or address for comparison.

    Normalization is intentionally CONSERVATIVE. It only
    removes representational noise:

    * surrounding whitespace
    * letter case
    * IPv6 brackets ``[::1]`` -> ``::1``
    * an inet mask suffix ``127.0.0.1/32`` -> ``127.0.0.1``
    * the IPv4-mapped IPv6 prefix
      ``::ffff:127.0.0.1`` -> ``127.0.0.1``

    It does NOT translate between different hosts.
    ``localhost`` stays ``localhost`` and is therefore
    NOT equal to ``127.0.0.1``: the expected-host
    contract requires the operator to state the host
    that DATABASE_URL actually uses.
    """
    if value is None:
        return ""

    host = value.strip().lower()

    if host.startswith("[") and host.endswith("]"):
        host = host[1:-1].strip()

    if "/" in host:
        host = host.split("/", 1)[0].strip()

    if host.startswith("::ffff:") and "." in host:
        host = host[len("::ffff:"):]

    return host


def _is_loopback_address(value: str | None) -> bool:
    return (
        normalize_host(value)
        in LOOPBACK_ADDRESSES
    )


def is_private_address(value: str | None) -> bool:
    """True for RFC1918 / link-local / ULA addresses.

    Used ONLY by the container rule. A public/global
    address is never accepted as a B09B test server,
    even if the operator pins it explicitly.
    """
    host = normalize_host(value)

    if not host:
        return False

    try:
        addr = ipaddress.ip_address(host)

    except ValueError:
        return False

    if addr.is_loopback:
        return True

    return bool(
        addr.is_private and not addr.is_global
    )


def _is_loopback_host(host: str | None) -> bool:
    """Only explicit loopback hosts are accepted.

    ``None`` (Unix-domain socket) is NOT accepted:
    without a TCP peer the connected server address
    cannot be proven, and the guard fails closed rather
    than assuming a socket is local.
    """
    if host is None:
        return False

    return normalize_host(host) in LOOPBACK_HOSTS


def expected_server_addresses(
    expected_host: str,
) -> frozenset[str]:
    """Addresses ``inet_server_addr()`` may report.

    * IP literal expected host -> exactly that address.
    * ``localhost`` -> either loopback address, because
      the resolver may choose IPv4 or IPv6.
    """
    host = normalize_host(expected_host)

    if host in LOOPBACK_ADDRESSES:
        return frozenset({host})

    if host in LOOPBACK_HOST_NAMES:
        return LOOPBACK_ADDRESSES

    raise UnsafeTestDatabaseError(
        f"{EXPECTED_HOST_ENV}={expected_host!r} "
        "bukan host loopback; B09B menolak "
        "menjalankan operasi destruktif di host "
        "non-loopback."
    )


# =====================================================
# IDENTITY
# =====================================================


@dataclass(frozen=True)
class SafeTestIdentity:
    """Verified identity of the local test database.

    Contains NO password. ``database_url`` still renders
    the password when stringified, so it must never be
    printed. Use :meth:`describe` for reports.
    """

    database_url: str
    driver: str
    host: str
    expected_host: str
    connected_server_address: str
    connected_client_address: str
    port: int
    database: str
    user: str
    expected_port: int
    server_reported_port: int | None
    postmaster_start_time: str
    schema_pattern: str

    def describe(self) -> str:
        """Human readable, secret free."""
        return "\n".join(
            [
                "B09B SAFE TEST IDENTITY",
                f"  driver          : {self.driver}",
                f"  host            : {self.host}",
                (
                    "  expected host   : "
                    f"{self.expected_host}"
                ),
                (
                    "  server address  : "
                    f"{self.connected_server_address}"
                ),
                (
                    "  client address  : "
                    f"{self.connected_client_address}"
                ),
                f"  port            : {self.port}",
                (
                    "  server port     : "
                    f"{self.server_reported_port}"
                ),
                (
                    "  database        : "
                    f"{self.database}"
                ),
                f"  user            : {self.user}",
                (
                    "  postmaster start: "
                    f"{self.postmaster_start_time}"
                ),
                (
                    "  schema          : "
                    f"{self.schema_pattern}"
                ),
                (
                    "  APP_ENV         : "
                    f"{os.getenv('APP_ENV', '')}"
                ),
                (
                    "  marker          : "
                    f"{TEST_FLAG_NAME}="
                    f"{os.getenv(TEST_FLAG_NAME, '')}"
                ),
                "  password        : <redacted>",
            ]
        )


def _check_production_database_name(
    database: str,
) -> None:
    name = database.strip().lower()

    if name in PRODUCTION_DATABASE_NAMES:
        raise UnsafeTestDatabaseError(
            f"Database {database!r} adalah nama "
            "database production/berbahaya. "
            "B09B menolak menjalankan operasi "
            "destruktif di sini."
        )

    for fragment in PRODUCTION_NAME_FRAGMENTS:
        if fragment in name:
            raise UnsafeTestDatabaseError(
                f"Database {database!r} mengandung "
                f"fragment {fragment!r} yang "
                "menandakan database "
                "production/staging/live. Ditolak."
            )

    if not any(
        fragment in name
        for fragment in REQUIRED_DATABASE_FRAGMENTS
    ):
        raise UnsafeTestDatabaseError(
            f"Database {database!r} tidak terlihat "
            "seperti database test (harus "
            "mengandung 'test' atau 'ci'). Ditolak."
        )


def _validate_url_shape(
    url: URL,
) -> None:
    if url.get_backend_name() != "postgresql":
        raise UnsafeTestDatabaseError(
            "B09B PostgreSQL tests memerlukan "
            f"driver postgresql, got "
            f"{url.get_backend_name()!r}."
        )

    if url.drivername != REQUIRED_DRIVER:
        raise UnsafeTestDatabaseError(
            f"DATABASE_URL harus memakai "
            f"{REQUIRED_DRIVER}, got "
            f"{url.drivername!r}."
        )

    if url.database is None:
        raise UnsafeTestDatabaseError(
            "DATABASE_URL harus menyebut database "
            "secara eksplisit."
        )

    if url.username is None:
        raise UnsafeTestDatabaseError(
            "DATABASE_URL harus menyebut user "
            "database secara eksplisit."
        )

    if url.host is None or not str(url.host).strip():
        raise UnsafeTestDatabaseError(
            "DATABASE_URL harus menyebut host TCP "
            "loopback secara eksplisit. Koneksi "
            "Unix socket ditolak karena "
            "inet_server_addr() tidak dapat "
            "membuktikan alamat server."
        )

    if not _is_loopback_host(url.host):
        raise UnsafeTestDatabaseError(
            "PostgreSQL test hanya boleh "
            "loopback/local. Got host "
            f"{url.host!r}."
        )


def _query_identity(
    database_url: str,
    *,
    application_name: str,
) -> dict[str, object]:
    """One independent connection -> one identity row."""
    engine = create_engine(
        database_url,
        connect_args={
            "connect_timeout": 10,
            "options": (
                "-capplication_name="
                f"{application_name}"
            ),
        },
        poolclass=None,
    )

    try:
        with engine.connect() as conn:
            row = (
                conn.execute(text(IDENTITY_QUERY))
                .mappings()
                .one()
            )

            return dict(row)

    finally:
        engine.dispose()


def _server_identity(
    database_url: str,
) -> dict[str, object]:
    """Identity proven by TWO independent connections.

    Two separate engines, two separate connections, two
    distinct ``application_name`` values. Every field in
    :data:`IDENTITY_COMPARISON_KEYS` must be identical.
    A difference means the two connections did not land
    on the same server/database/user, which the guard
    treats as unprovable identity.
    """
    first = _query_identity(
        database_url,
        application_name=IDENTITY_APP_NAME_A,
    )
    second = _query_identity(
        database_url,
        application_name=IDENTITY_APP_NAME_B,
    )

    for key in IDENTITY_COMPARISON_KEYS:
        left = first.get(key)
        right = second.get(key)

        if str(left) != str(right):
            raise UnsafeTestDatabaseError(
                "Dua koneksi independen melaporkan "
                f"identitas berbeda pada {key!r}: "
                f"{left!r} != {right!r}. Identitas "
                "server tidak dapat dibuktikan; "
                "B09B menolak melanjutkan."
            )

    return first


def _is_containerized(
    server: dict[str, object],
) -> bool:
    """PostgreSQL di container melaporkan port
    internal (biasanya 5432) melalui
    ``inet_server_port()`` dan ``current_setting('port')``
    meskipun host memakai port mapping berbeda.

    Deteksi konservatif: server melihat dirinya di port
    default postgres. Dalam kondisi itu port host TIDAK
    dapat diverifikasi dari sisi server, dan guard
    menolak berasumsi lebih jauh: ``expected_port`` tetap
    diwajibkan cocok dengan DATABASE_URL, dan
    alamat/database/user/owner tetap diwajibkan cocok.
    """
    return (
        int(server.get("server_port") or 0) == 5432
        or int(server.get("setting_port") or 0) == 5432
    )


def _assert_connected_address(
    server: dict[str, object],
    *,
    expected_host: str,
    url_host: str,
) -> str:
    """Prove WHERE the connection actually landed.

    Returns the normalized ``inet_server_addr()`` value.
    Raises when the connected address cannot be proven
    local under either the direct rule or the explicit
    container rule.
    """
    raw_addr = server.get("server_addr")

    if raw_addr is None or not str(raw_addr).strip():
        raise UnsafeTestDatabaseError(
            "inet_server_addr() NULL: koneksi tidak "
            "memakai TCP (Unix socket) atau alamat "
            "server tidak dapat dibaca. Identitas "
            "alamat server TIDAK dapat dibuktikan, "
            "jadi B09B menolak menjalankan DDL "
            "destruktif. Gunakan TCP."
        )

    server_addr = normalize_host(str(raw_addr))
    client_addr = server.get("client_addr")

    explicit = read_str_env(
        EXPECTED_SERVER_ADDR_ENV,
        required=False,
    )

    # ---- direct rule: loopback server address ----
    if _is_loopback_address(server_addr):
        allowed = expected_server_addresses(
            expected_host
        )

        if explicit is not None:
            pinned = normalize_host(explicit)

            if not _is_loopback_address(pinned):
                raise UnsafeTestDatabaseError(
                    f"{EXPECTED_SERVER_ADDR_ENV}="
                    f"{explicit!r} tidak loopback "
                    "sementara server melaporkan "
                    f"alamat loopback {server_addr!r}; "
                    "deklarasi dan kenyataan tidak "
                    "cocok. Ditolak."
                )

            allowed = frozenset({pinned})

        if server_addr not in allowed:
            raise UnsafeTestDatabaseError(
                "inet_server_addr() "
                f"{server_addr!r} tidak termasuk "
                "alamat yang diharapkan "
                f"{sorted(allowed)!r} untuk expected "
                f"host {expected_host!r}."
            )

        if client_addr is not None and str(
            client_addr
        ).strip():
            if not _is_loopback_address(
                str(client_addr)
            ):
                raise UnsafeTestDatabaseError(
                    "inet_client_addr() "
                    f"{client_addr!r} bukan alamat "
                    "loopback; koneksi ini bukan "
                    "koneksi lokal."
                )

        return server_addr

    # ---- container rule (explicit, opt-in) ----
    #
    # The server reports a NON-loopback address. This is
    # normal for PostgreSQL in a container published on
    # a loopback host port: the backend sees its own
    # private container address, and the client is the
    # local port-forwarding proxy.
    #
    # It is accepted ONLY when every condition holds.
    if not _is_loopback_address(url_host):
        raise UnsafeTestDatabaseError(
            "inet_server_addr() "
            f"{server_addr!r} bukan loopback DAN "
            f"DATABASE_URL host {url_host!r} juga "
            "bukan loopback. Koneksi ini menuju "
            "server NON-LOKAL dan ditolak."
        )

    if not is_private_address(server_addr):
        raise UnsafeTestDatabaseError(
            "inet_server_addr() "
            f"{server_addr!r} adalah alamat "
            "publik/global. B09B menolak alamat "
            "publik walaupun dinyatakan eksplisit."
        )

    if explicit is None:
        raise UnsafeTestDatabaseError(
            "inet_server_addr() "
            f"{server_addr!r} bukan loopback. "
            "Bentuk ini hanya diterima untuk "
            "PostgreSQL di container yang "
            "dipublikasikan ke port loopback host, "
            "dan HARUS dinyatakan eksplisit lewat "
            f"{EXPECTED_SERVER_ADDR_ENV}="
            f"{server_addr}. Tanpa deklarasi itu "
            "identitas alamat server dianggap tidak "
            "terbukti dan B09B menolak."
        )

    pinned = normalize_host(explicit)

    if pinned != server_addr:
        raise UnsafeTestDatabaseError(
            f"{EXPECTED_SERVER_ADDR_ENV}="
            f"{explicit!r} (normalized {pinned!r}) "
            "!= inet_server_addr() "
            f"{server_addr!r}. Alamat server yang "
            "dinyatakan tidak cocok dengan alamat "
            "yang benar-benar terhubung."
        )

    if not is_private_address(pinned):
        raise UnsafeTestDatabaseError(
            f"{EXPECTED_SERVER_ADDR_ENV}="
            f"{explicit!r} bukan alamat privat; "
            "ditolak."
        )

    # The proxy hop must be visible and private, so the
    # container rule cannot be used to wave through a
    # connection whose client side is unknown.
    if client_addr is None or not str(
        client_addr
    ).strip():
        raise UnsafeTestDatabaseError(
            "inet_client_addr() NULL sementara "
            "inet_server_addr() "
            f"{server_addr!r} bukan loopback. Hop "
            "proxy tidak dapat dibuktikan, jadi "
            "B09B menolak."
        )

    if not is_private_address(str(client_addr)):
        raise UnsafeTestDatabaseError(
            "inet_client_addr() "
            f"{client_addr!r} bukan alamat privat; "
            "koneksi ini tidak terbukti berasal "
            "dari proxy lokal."
        )

    return server_addr


def assert_safe_local_test_database(
    *,
    schema_prefix: str = SCHEMA_PREFIX,
) -> SafeTestIdentity:
    """Fail-closed verification of the test database.

    Raises ``UnsafeTestDatabaseError`` when anything
    about the environment or the connected server is
    not an unquestionably local, dedicated test
    database.

    Stage 1 opens NO connection: every environment or
    DATABASE_URL mismatch is rejected before any socket
    exists. Stage 2 then proves the connected server
    identity over two independent connections.

    Returns the verified identity. Call this BEFORE any
    ``CREATE``/``DROP`` schema statement.
    """
    # ---- Stage 1: environment gates (no I/O) ----
    app_env = os.getenv("APP_ENV", "")

    if app_env != TEST_ENV_VALUE:
        raise UnsafeTestDatabaseError(
            "APP_ENV harus persis 'test', got "
            f"{app_env!r}."
        )

    marker = os.getenv(TEST_FLAG_NAME, "")

    if marker != "1":
        raise UnsafeTestDatabaseError(
            f"{TEST_FLAG_NAME} harus '1', got "
            f"{marker!r}."
        )

    database_url = os.getenv("DATABASE_URL", "")

    if not database_url.strip():
        raise UnsafeTestDatabaseError(
            "DATABASE_URL kosong."
        )

    url = make_url(database_url)
    _validate_url_shape(url)

    expected_host = read_str_env(
        EXPECTED_HOST_ENV
    )
    expected_database = read_str_env(
        EXPECTED_DATABASE_ENV
    )
    expected_user = read_str_env(
        EXPECTED_USER_ENV
    )
    expected_port = read_int_env(
        EXPECTED_PORT_ENV
    )

    assert expected_host is not None
    assert expected_database is not None
    assert expected_user is not None
    assert expected_port is not None

    # Expected host must be loopback and must match the
    # DATABASE_URL host EXACTLY after normalization.
    allowed_server_addresses = (
        expected_server_addresses(expected_host)
    )

    url_host = normalize_host(str(url.host))
    wanted_host = normalize_host(expected_host)

    if url_host != wanted_host:
        raise UnsafeTestDatabaseError(
            "DATABASE_URL host "
            f"{url.host!r} (normalized "
            f"{url_host!r}) != "
            f"{EXPECTED_HOST_ENV} "
            f"{expected_host!r} (normalized "
            f"{wanted_host!r}). Host test harus "
            "dinyatakan eksplisit dan cocok "
            "persis."
        )

    _check_production_database_name(
        expected_database
    )
    _check_production_database_name(
        str(url.database)
    )

    if url.port is None:
        raise UnsafeTestDatabaseError(
            "DATABASE_URL harus menyebut port "
            "secara eksplisit (tidak boleh "
            "mengandalkan default)."
        )

    if str(url.database) != expected_database:
        raise UnsafeTestDatabaseError(
            "DATABASE_URL database "
            f"{url.database!r} != expected "
            f"{expected_database!r}."
        )

    if url.username != expected_user:
        raise UnsafeTestDatabaseError(
            "DATABASE_URL user "
            f"{url.username!r} != expected "
            f"{expected_user!r}."
        )

    if url.port != expected_port:
        raise UnsafeTestDatabaseError(
            "DATABASE_URL port "
            f"{url.port!r} != expected "
            f"{expected_port!r}."
        )

    assert allowed_server_addresses

    # ---- Stage 2: verify against the server ----
    server = _server_identity(database_url)

    if server["db_name"] != expected_database:
        raise UnsafeTestDatabaseError(
            "current_database() "
            f"{server['db_name']!r} != "
            f"expected {expected_database!r}."
        )

    if server["db_user"] != expected_user:
        raise UnsafeTestDatabaseError(
            "current_user "
            f"{server['db_user']!r} != "
            f"expected {expected_user!r}."
        )

    connected_address = _assert_connected_address(
        server,
        expected_host=expected_host,
        url_host=url_host,
    )

    reported_port = server["server_port"]
    reported_port_int: int | None = None

    if reported_port is not None:
        reported_port_int = int(reported_port)

        # ``inet_server_port()`` melaporkan port
        # tempat backend menerima koneksi. Untuk
        # PostgreSQL di container dengan port mapping,
        # nilainya adalah port internal (mis. 5432),
        # bukan port host yang dipakai klien. Karena
        # itu port ini hanya diwajibkan cocok untuk
        # server lokal non-container.
        if not _is_containerized(server):
            if reported_port_int != expected_port:
                raise UnsafeTestDatabaseError(
                    "inet_server_port() "
                    f"{reported_port!r} != "
                    f"expected {expected_port!r}."
                )
        elif reported_port_int > 65535:
            raise UnsafeTestDatabaseError(
                "inet_server_port() tidak valid: "
                f"{reported_port!r}."
            )

    setting_port = server["setting_port"]

    if setting_port is not None:
        setting_port_int = int(setting_port)

        if setting_port_int != expected_port and not (
            _is_containerized(server)
            and setting_port_int == 5432
        ):
            raise UnsafeTestDatabaseError(
                "server port setting "
                f"{setting_port!r} != expected "
                f"{expected_port!r}."
            )

    database_owner = server["database_owner"]

    if database_owner != expected_user:
        raise UnsafeTestDatabaseError(
            "Database owner "
            f"{database_owner!r} tidak sama "
            f"dengan expected test user "
            f"{expected_user!r}; database ini "
            "bukan database test milik user test."
        )

    client_address = server.get("client_addr")

    return SafeTestIdentity(
        database_url=database_url,
        driver=url.drivername,
        host=str(url.host),
        expected_host=expected_host,
        connected_server_address=connected_address,
        connected_client_address=(
            ""
            if client_address is None
            else str(client_address)
        ),
        port=expected_port,
        database=expected_database,
        user=expected_user,
        expected_port=expected_port,
        server_reported_port=reported_port_int,
        postmaster_start_time=str(
            server.get("postmaster_start_time", "")
        ),
        schema_pattern=(
            f"{schema_prefix}_<pid>_<uuid4>"
        ),
    )


def render_identity_report(
    identity: SafeTestIdentity,
) -> str:
    """ASCII-only report safe to paste into a ticket."""
    return identity.describe().replace(
        "<redacted>", "REDACTED"
    )


# =====================================================
# UNIQUE, OWNED SCHEMA
# =====================================================


def generate_unique_schema_name(
    prefix: str = SCHEMA_PREFIX,
) -> str:
    """Unique schema per test process/run.

    Parallel pytest processes each get a distinct name,
    so they cannot drop each other's schema.
    """
    token = uuid.uuid4().hex

    return f"{prefix}_{os.getpid()}_{token}"


def _regex_for_owned_schema(
    prefix: str,
) -> str:
    return f"^{prefix}_[0-9]+_[0-9a-f]{{32}}$"


class SchemaOwnership:
    """Creates and owns exactly one schema.

    ``create()`` may be called ONCE per instance. A
    second call is refused even after ``drop()``, so a
    single owner can never leave an orphan schema
    behind by silently forgetting the first one.

    ``drop()`` removes only the exact schema this run
    created, and only if the name still matches this
    run's ownership pattern and the recorded name. It
    then CLEARS the ownership state, so a second
    ``drop()`` returns ``False`` instead of reporting
    another success.
    """

    def __init__(
        self,
        identity: SafeTestIdentity,
        *,
        prefix: str = SCHEMA_PREFIX,
        search_path_engine=None,
    ):
        self._identity = identity
        self._prefix = prefix
        self._name: str | None = None
        self._create_count = 0
        self._dropped_name: str | None = None
        self._search_path_engine = (
            search_path_engine
        )

    @property
    def name(self) -> str:
        if self._name is None:
            raise UnsafeSchemaNameError(
                "Schema tidak dimiliki run ini "
                "(belum dibuat atau sudah "
                "di-drop); guard menolak operasi "
                "schema."
            )

        return self._name

    @property
    def created(self) -> bool:
        return self._name is not None

    @property
    def create_count(self) -> int:
        return self._create_count

    @property
    def dropped_name(self) -> str | None:
        """Last schema name this instance dropped."""
        return self._dropped_name

    def admin_engine(self):
        return create_engine(
            self._identity.database_url,
            connect_args={
                "connect_timeout": 10
            },
        )

    def scoped_engine(self):
        return create_engine(
            self._identity.database_url,
            connect_args={
                "connect_timeout": 10,
                "options": (
                    "-csearch_path="
                    f"{self.name}"
                ),
            },
            poolclass=None,
        )

    def _assert_owned_name(
        self,
        name: str,
    ) -> None:
        if self._name is None:
            raise UnsafeSchemaNameError(
                "Tidak ada schema yang dimiliki "
                "run ini; DROP ditolak."
            )

        if name != self._name:
            raise UnsafeSchemaNameError(
                f"DROP ditolak: {name!r} bukan "
                f"schema milik run ini "
                f"({self._name!r})."
            )

        if not re.match(
            _regex_for_owned_schema(self._prefix),
            name,
        ):
            raise UnsafeSchemaNameError(
                f"DROP ditolak: {name!r} tidak "
                "sesuai pola schema milik run "
                "ini."
            )

        pid_token = f"_{os.getpid()}_"

        if pid_token not in name:
            raise UnsafeSchemaNameError(
                f"DROP ditolak: {name!r} bukan "
                "schema milik proses ini."
            )

    def create(self) -> str:
        """Validate ownership, then create the schema.

        No DDL happens before the checks below succeed,
        and exactly one schema may ever be created by
        one instance.
        """
        if self._create_count:
            raise UnsafeSchemaNameError(
                "SchemaOwnership hanya boleh "
                "membuat SATU schema per instance. "
                "create() sudah dipanggil "
                f"{self._create_count}x "
                f"(schema terakhir: "
                f"{self._name or self._dropped_name!r}"
                "). Buat instance baru bila "
                "benar-benar diperlukan."
            )

        _check_production_database_name(
            self._identity.database
        )

        name = generate_unique_schema_name(
            self._prefix
        )

        engine = self.admin_engine()

        try:
            with engine.connect().execution_options(
                isolation_level="AUTOCOMMIT"
            ) as conn:
                conn.execute(
                    text(
                        "CREATE SCHEMA "
                        f"{name}"
                    )
                )

        finally:
            engine.dispose()

        self._name = name
        self._create_count += 1

        return name

    def exists(self) -> bool:
        if self._name is None:
            return False

        engine = self.admin_engine()

        try:
            with engine.connect() as conn:
                return bool(
                    conn.execute(
                        text(
                            "SELECT 1 FROM "
                            "pg_namespace "
                            "WHERE nspname = :name"
                        ),
                        {"name": self._name},
                    ).scalar()
                )

        finally:
            engine.dispose()

    def drop(self) -> bool:
        """Drop ONLY the exact owned schema.

        Safe to call twice: the second call returns
        ``False`` because ownership was cleared by the
        first successful drop.
        """
        if self._name is None:
            return False

        self._assert_owned_name(self._name)

        target = self._name

        engine = self.admin_engine()

        try:
            with engine.connect().execution_options(
                isolation_level="AUTOCOMMIT"
            ) as conn:
                conn.execute(
                    text(
                        "DROP SCHEMA IF EXISTS "
                        f"{target} CASCADE"
                    )
                )

        finally:
            engine.dispose()

        # Ownership is released only after the DROP
        # actually ran.
        self._name = None
        self._dropped_name = target

        return True


def make_pgoptions(
    schema: str,
) -> str:
    """Server side search_path for callers that must drive a
    tool which opens its OWN connections.

    ``PGOPTIONS`` is inherited by every libpq connection the
    process makes. The B09B migration rehearsal no longer
    relies on this at all: it pins the session
    ``search_path`` on the exact connection Alembic is
    handed (see :func:`apply_session_search_path`) and
    proves that connection is the one executing DDL, so the
    process environment cannot silently redirect it.
    """
    return f"-csearch_path={schema}"


# =====================================================
# MIGRATION REHEARSAL: SAME-CONNECTION ISOLATION
# =====================================================
#
# Blocker B09B #5: the rehearsal used to verify
# ``SHOW search_path`` / ``current_schema()`` on ONE
# connection and then let Alembic open a DIFFERENT
# connection in ``migrations/env.py``. The connection
# proven safe was therefore not necessarily the
# connection that ran the migration DDL.
#
# The helpers below close that gap:
#
# * ``config.attributes["connection"]`` is the Alembic
#   external-connection slot env.py consumes;
# * the guard opens the rehearsal connection, pins its
#   SESSION search_path, and records its PostgreSQL
#   backend identity:
#
#       - ``pg_backend_pid()``      (backend identity)
#       - ``id(connection)``        (Python object identity)
#       - transaction branch        (SQLAlchemy object state)
#
#   BEFORE any migration DDL runs;
# * the migration then executes through that exact
#   object, and the same identity checks run AFTER;
# * the env.py registry records the connection env.py
#   actually consumed, and the rehearsal asserts that
#   recorded object IS the verified object.
#
# A replacement connection would show a different backend
# PID, a different ``id()``, and would not appear in the
# registry, so the proof fails rather than passes.

# The Alembic external-connection attribute name.
SUPPLIED_CONNECTION_ATTRIBUTE = "connection"

#: Backend identity statement. ``pg_backend_pid()`` is the
#: PID of the PostgreSQL backend serving THIS connection.
BACKEND_PID_QUERY = "SELECT pg_backend_pid()"

#: Rehearsal schema name format, by construction. SQL
#: interpolation uses the same pattern as the ownership
#: guard in :mod:`b09b_postgres_guard` itself.
_MIGRATION_OWNED_SCHEMA_REGEX = (
    r"^[A-Za-z_][A-Za-z0-9_]*$"
)


def assert_owned_schema_identifier(
    schema: str,
) -> None:
    """Validate a schema name before SQL interpolation.

    ``SET search_path`` cannot take a bind parameter, so
    the identifier is interpolated. Only the conservative
    identifier shape this suite generates is accepted, and
    ``public`` is refused outright. Anything else raises
    before any statement is sent.
    """
    if not schema:
        raise UnsafeSchemaNameError(
            "schema kosong tidak boleh dipakai sebagai "
            "identifier."
        )

    if schema == PUBLIC_SCHEMA_NAME:
        raise UnsafeSchemaNameError(
            "schema 'public' tidak boleh dipakai sebagai "
            "schema rehearsal."
        )

    if not re.match(
        _MIGRATION_OWNED_SCHEMA_REGEX,
        schema,
    ):
        raise UnsafeSchemaNameError(
            f"schema {schema!r} tidak sesuai pola "
            "identifier milik run ini; SQL ditolak."
        )


def quote_schema_identifier(schema: str) -> str:
    """A safely quoted SQL identifier for ``schema``.

    Validation happens first (see
    :func:`assert_owned_schema_identifier`); the value is
    then double-quoted and internal double quotes are
    doubled, so the result is safe to interpolate.
    """
    assert_owned_schema_identifier(schema)

    return '"' + schema.replace('"', '""') + '"'


def quote_schema_literal(schema: str) -> str:
    """A safely quoted SQL string literal for ``schema``."""
    assert_owned_schema_identifier(schema)

    return "'" + schema.replace("'", "''") + "'"


def apply_session_search_path(
    connection: Any,
    *,
    owned_schema: str,
) -> str:
    """Pin the SESSION search_path on ``connection``.

    Explicit ``SET`` on the owned connection, instead of
    relying only on the process level ``PGOPTIONS``
    environment variable: the setting belongs to the
    connection that will run the migration, so it cannot
    drift to another connection.

    Returns the effective ``SHOW search_path`` value.
    """
    quoted = quote_schema_identifier(owned_schema)

    connection.execute(
        text(f"SET search_path TO {quoted}")
    )

    search_path = connection.execute(
        text("SHOW search_path")
    ).scalar()

    return "" if search_path is None else str(search_path)


def apply_rehearsal_application_name(
    connection: Any,
    *,
    application_name: str,
) -> str:
    """Tag ``connection`` for ``pg_stat_activity``.

    Used to prove, from an INDEPENDENT observer connection,
    that the rehearsal leaves no backend behind and none
    ``idle in transaction``. Parameterized through
    ``set_config``, so the name is never interpolated.
    """
    name = (application_name or "").strip()

    if not name:
        raise UnsafeTestDatabaseError(
            "application_name rehearsal kosong."
        )

    if not re.match(
        r"^[A-Za-z0-9_.:-]+$",
        name,
    ):
        raise UnsafeTestDatabaseError(
            f"application_name {application_name!r} "
            "mengandung karakter yang tidak diizinkan."
        )

    applied = connection.execute(
        text(
            "SELECT set_config("
            "'application_name', :name, false)"
        ),
        {"name": name},
    ).scalar()

    return "" if applied is None else str(applied)




@dataclass(frozen=True)
class ConnectionIdentity:
    """Identity of one live SQLAlchemy connection.

    Captures the identity channels that actually matter:

    * ``backend_pid`` - the PostgreSQL backend this
      connection is talking to. Independent of Python
      object bookkeeping, so it proves the DDL ran on the
      verified SERVER SESSION;
    * the ``Connection`` OBJECT ITSELF (held by strong
      reference, so nothing can reuse its ``id()`` and
      masquerade as the verified connection while the
      proof is alive);
    * its ``id()`` for readable diagnostics;
    * the transaction branch, and the effective schema read
      back from the server at capture time.
    """

    backend_pid: int
    connection: Any
    object_id: int
    transaction_branch: int | None
    search_path: str
    current_schema: str

    def describe(self) -> str:
        return (
            f"ConnectionIdentity(backend_pid="
            f"{self.backend_pid}, object_id="
            f"{self.object_id}, branch="
            f"{self.transaction_branch}, "
            f"current_schema={self.current_schema!r})"
        )


def connection_identity(
    connection: Any,
    *,
    owned_schema: str | None = None,
) -> ConnectionIdentity:
    """Read the identity of a live connection, read-only.

    When ``owned_schema`` is given, the effective schema is
    also proven on this very connection (fail closed).
    """
    pid = connection.execute(
        text(BACKEND_PID_QUERY)
    ).scalar()

    if pid is None:
        raise UnsafeMigrationSearchPathError(
            "pg_backend_pid() NULL: identitas backend "
            "koneksi tidak dapat dibuktikan. Ditolak."
        )

    if owned_schema is None:
        (
            search_path,
            current_schema,
        ) = read_effective_search_path(connection)

    else:
        (
            search_path,
            current_schema,
        ) = verify_connection_is_in_owned_schema(
            connection,
            owned_schema=owned_schema,
        )

    transaction = getattr(
        connection, "get_transaction", None
    )

    branch: int | None = None

    if callable(transaction):
        current = transaction()

        branch = (
            None
            if current is None
            else id(current)
        )

    return ConnectionIdentity(
        backend_pid=int(pid),
        connection=connection,
        object_id=id(connection),
        transaction_branch=branch,
        search_path=search_path,
        current_schema=current_schema,
    )


@dataclass(frozen=True)
class SameConnectionProof:
    """Evidence that the verified connection is the one
    Alembic used for DDL."""

    verified: ConnectionIdentity
    observed: ConnectionIdentity
    supplied_by_caller: bool
    consumed_by_env: bool
    env_registry_size: int
    env_registry_object_ids: tuple[int, ...]

    def describe(self) -> str:
        return "\n".join(
            [
                "B09B SAME-CONNECTION PROOF",
                (
                    "  verified       : "
                    f"{self.verified.describe()}"
                ),
                (
                    "  observed (DDL) : "
                    f"{self.observed.describe()}"
                ),
                (
                    "  supplied by caller : "
                    f"{self.supplied_by_caller}"
                ),
                (
                    "  consumed by env.py : "
                    f"{self.consumed_by_env}"
                ),
                (
                    "  env registry size  : "
                    f"{self.env_registry_size}"
                ),
                (
                    "  env registry ids   : "
                    f"{list(self.env_registry_object_ids)}"
                ),
            ]
        )


def verify_same_connection(
    verified: ConnectionIdentity,
    observed: ConnectionIdentity,
    *,
    supplied_by_caller: bool,
    env_registry: list | None = None,
    ddl_connection: Any = None,
) -> SameConnectionProof:
    """Fail closed unless the verified connection ran DDL.

    The proof uses OBJECT identity (``is``, plus the
    PostgreSQL backend PID), NOT an equivalent URL or
    config: a replacement connection differs in both, and
    a rebuilt connection cannot reuse the verified
    object's ``id()`` because the verified
    :class:`ConnectionIdentity` holds a strong reference to
    the connection itself.

    ``ddl_connection`` is the connection Alembic actually
    executed through, when the caller can observe it (for
    example because env.py registered it).
    """
    if not supplied_by_caller:
        raise UnsafeMigrationSearchPathError(
            "Rehearsal tidak menyerahkan connection lewat "
            f"config.attributes"
            f"[{SUPPLIED_CONNECTION_ATTRIBUTE!r}]; "
            "identitas koneksi tidak dapat dibuktikan."
        )

    if (
        observed.connection
        is not verified.connection
    ):
        raise UnsafeMigrationSearchPathError(
            "Koneksi yang dijalankan DDL bukan koneksi "
            "yang diverifikasi: object (id="
            f"{observed.object_id}) is not object (id="
            f"{verified.object_id}). Alembic membuka "
            "koneksi pengganti. Ditolak."
        )

    if observed.backend_pid != verified.backend_pid:
        raise UnsafeMigrationSearchPathError(
            "Koneksi yang dijalankan DDL bukan koneksi "
            "yang diverifikasi: PostgreSQL backend pid "
            f"{observed.backend_pid} != "
            f"{verified.backend_pid}. Alembic membuka "
            "koneksi pengganti. Ditolak."
        )

    if observed.current_schema != verified.current_schema:
        raise UnsafeMigrationSearchPathError(
            "Schema efektif berubah antara verifikasi dan "
            "DDL: "
            f"{observed.current_schema!r} != "
            f"{verified.current_schema!r}."
        )

    # NOTE on the transaction branch: it is deliberately NOT
    # compared here. Object identity and the backend PID
    # already prove it is the same connection, and Alembic
    # legitimately ends the verification transaction and
    # opens its own (with ``transaction_per_migration`` it
    # may even use several). Comparing branch ids would
    # reject that CORRECT behavior.

    registry_ids: tuple[int, ...] = ()

    consumed = False

    if env_registry is not None:
        registry_ids = tuple(
            id(item) for item in env_registry
        )

        consumed = any(
            item is verified.connection
            for item in env_registry
        )

        if not consumed:
            raise UnsafeMigrationSearchPathError(
                "env.py TIDAK mengonsumsi connection yang "
                "diverifikasi: id(object) "
                f"{verified.object_id} tidak ada di "
                "registry env.py "
                f"{list(registry_ids)}. Alembic "
                "menjalankan DDL di koneksi lain."
            )

    if ddl_connection is not None and (
        ddl_connection
        is not verified.connection
    ):
        raise UnsafeMigrationSearchPathError(
            "Alembic mengeksekusi DDL lewat connection "
            "lain (id="
            f"{id(ddl_connection)}), bukan connection "
            "yang diverifikasi (id="
            f"{verified.object_id}). Ditolak."
        )

    return SameConnectionProof(
        verified=verified,
        observed=observed,
        supplied_by_caller=True,
        consumed_by_env=consumed,
        env_registry_size=len(registry_ids),
        env_registry_object_ids=registry_ids,
    )


def close_supplied_connection(
    env_registry: list | None,
    *,
    connection: Any,
) -> None:
    """Fail closed if env.py closed the caller connection.

    Called by the harness after a migration, while it still
    owns the connection. env.py must leave the supplied
    connection open, so any ``closed``/``close`` evidence is
    a contract violation.
    """
    if env_registry is not None:
        for item in env_registry:
            if item is not connection:
                continue

            close_calls = getattr(
                item, "close_calls", None
            )

            if close_calls:
                raise UnsafeMigrationSearchPathError(
                    "env.py memanggil close() pada "
                    "connection milik caller "
                    f"({close_calls}x). Kepemilikan "
                    "connection harus tetap di caller."
                )

            break

    if getattr(connection, "closed", False):
        raise UnsafeMigrationSearchPathError(
            "Connection milik caller tertutup setelah "
            "migrasi; env.py tidak boleh menutupnya."
        )


@contextmanager
def external_migration_connection(
    database_url: str,
    *,
    owned_schema: str,
    application_name: str = "",
    screened_url: str | None = None,
):
    """Open the SINGLE rehearsal connection.

    The connection returned here is:

    1. opened on the owned database from ``database_url``
       (normally the output of
       :func:`build_migration_connection_url`, i.e. a URL
       that already pins the owned schema);
    2. pinned to the owned schema with a SESSION
       ``SET search_path``;
    3. verified on ITSELF (``SHOW search_path`` +
       ``current_schema()`` + ``public`` absent);
    4. identity-captured (``pg_backend_pid()``,
       ``id(connection)``, object reference) while still
       READ ONLY, so no transaction is left open by the
       verification.

    It yields ``(connection, identity)`` and the caller
    must pass that exact object to Alembic. The engine and
    connection belong to the caller: this context manager
    closes them on exit, which is why env.py must not.

    ``screened_url`` is the OPERATOR-SUPPLIED url that is
    checked for redirecting options/search_path before any
    connection is made. It defaults to ``database_url``
    (correct when the caller did not build a pinned URL);
    when the caller passes the pinned URL, the original
    safe URL is screened instead, because the pinned URL
    legitimately carries the owned-schema ``options``
    parameter.
    """
    assert_owned_schema_identifier(owned_schema)

    assert_url_has_no_search_path_options(
        database_url
        if screened_url is None
        else screened_url
    )

    engine = create_engine(
        database_url,
        connect_args={"connect_timeout": 10},
        poolclass=None,
    )

    connection = None

    try:
        connection = engine.connect()

        if application_name:
            apply_rehearsal_application_name(
                connection,
                application_name=application_name,
            )

        # Pin the session search_path on THIS connection.
        apply_session_search_path(
            connection,
            owned_schema=owned_schema,
        )

        # Verify, read-only, on THIS connection.
        identity = connection_identity(
            connection,
            owned_schema=owned_schema,
        )

        # Refuse to hand out an unverified or dirty
        # connection.
        if identity.current_schema != owned_schema:
            raise UnsafeMigrationSearchPathError(
                "current_schema() "
                f"{identity.current_schema!r} != "
                f"schema milik run ini "
                f"{owned_schema!r}."
            )

        if identity.search_path.strip() == "":
            raise UnsafeMigrationSearchPathError(
                "search_path efektif kosong; schema tidak "
                "dapat dibuktikan."
            )

        if PUBLIC_SCHEMA_NAME in [
            part.strip().replace('"', "")
            for part in identity.search_path.split(",")
            if part.strip()
        ]:
            raise UnsafeMigrationSearchPathError(
                "search_path efektif memuat 'public'; "
                "rehearsal menolak."
            )

        # SQLAlchemy autobegins on the first statement, so
        # the read-only verification above opened a
        # transaction. Leave the connection in a clean state
        # (no open transaction, no idle-in-transaction
        # backend) before Alembic configures its own
        # transaction lifecycle on it. A SESSION level
        # ``SET search_path`` is not affected by rollback.
        #
        # ``Connection.in_transaction`` is a METHOD in
        # SQLAlchemy 2.x, not a property, so it must be
        # called; ``getattr(..., "in_transaction")`` would
        # return a bound method that is always truthy.
        if connection.in_transaction():
            connection.rollback()

        if connection.in_transaction():
            raise UnsafeMigrationSearchPathError(
                "Verifikasi meninggalkan transaction "
                "terbuka pada connection rehearsal; "
                "Alembic akan mewarisi state yang salah."
            )

        yield connection, identity

    finally:
        if connection is not None:
            try:
                connection.close()

            except BaseException:
                pass

        engine.dispose()


def assert_database_has_no_idle_in_transaction_for(
    observer_connection: Any,
    *,
    application_name: str,
) -> int:
    """Number of backends in ``idle in transaction``.

    ``observer_connection`` must observe the same database
    as the rehearsal. Returns the count; the caller
    asserts it is zero.
    """
    value = observer_connection.execute(
        text(
            "SELECT count(*) "
            "FROM pg_stat_activity "
            "WHERE datname = current_database() "
            "AND application_name = :name "
            "AND state = 'idle in transaction'"
        ),
        {"name": application_name},
    ).scalar()

    return int(value or 0)


# =====================================================
# MIGRATION REHEARSAL: FAIL-CLOSED SEARCH_PATH
# =====================================================
#
# A ``DATABASE_URL`` connection option is the client's
# way to set arbitrary PostgreSQL parameters. The
# ``options`` parameter, for instance
# ``?options=-csearch_path%3Dpublic``, is transmitted on
# EVERY connect and OVERRIDES the ``PGOPTIONS``
# environment variable. That means a URL the operator
# (or a copied env value) carries can silently send
# Alembic DDL to ``public`` even though PGOPTIONS points
# at the owned disposable schema.
#
# The functions below make that impossible: the URL is
# inspected BEFORE any migration DDL, every entry in the
# parameter name space ``options``/``search_path`` is
# rejected outright, and the schema that Alembic will
# actually use is proven by querying the server over the
# SAME connection Alembic uses.

# URL query parameter names that PostgreSQL redirect to
# the session. ``options`` carries ``-c`` settings such
# as ``search_path``; ``search_path`` is not a real
# libpq parameter but is refused explicitly because a
# user could try it. All comparisons are case
# insensitive.
FORBIDDEN_URL_PARAMETER_NAMES = frozenset(
    {
        "options",
        "search_path",
    }
)

# ``-c name=value`` tokens inside a PostgreSQL ``options``
# string, tolerant of ``-cname=value`` (no space).
_OPTIONS_C_REGEX = re.compile(
    r"-c\s*([A-Za-z_][A-Za-z0-9_]*)\s*="
)

# The only schema that may ever be effective during the
# rehearsal.
PUBLIC_SCHEMA_NAME = "public"


def _iter_url_query_pairs(
    database_url: str,
) -> list[tuple[str, str]]:
    """Every query parameter pair, decoded, order kept.

    Uses BOTH parsers deliberately so a value that hides
    from one is still seen by the other.
    """
    parts = urlsplit(database_url)

    pairs = [
        (name, value)
        for name, value in parse_qsl(
            parts.query,
            keep_blank_values=True,
        )
    ]

    for name, values in parse_qs(
        parts.query,
        keep_blank_values=True,
    ).items():
        for value in values:
            pair = (name, value)

            if pair not in pairs:
                pairs.append(pair)

    return pairs


def assert_url_has_no_search_path_options(
    database_url: str,
) -> None:
    """Reject a DATABASE_URL that can redirect DDL.

    Fail-closed BEFORE any migration DDL:

    * any query parameter named ``options`` or
      ``search_path`` (case insensitive) is rejected, no
      matter its value;
    * and as defense in depth, the DECODED query string
      is searched for the literal token ``search_path``
      so an engineered name or double encoding cannot
      smuggle it past.

    There is no allow-list for these names: the rehearsal
    never needs them, because the schema is pinned through
    the connection the rehearsal itself builds.
    """
    raw_query = urlsplit(
        database_url
    ).query

    for name, value in _iter_url_query_pairs(
        database_url
    ):
        if name.strip().lower() in (
            FORBIDDEN_URL_PARAMETER_NAMES
        ):
            raise UnsafeMigrationSearchPathError(
                "DATABASE_URL memakai connection "
                f"parameter {name!r} yang dapat "
                "mengarahkan Alembic keluar dari "
                "schema rehearsal. Nilai "
                f"{value!r} ditolak sebelum DDL "
                "apa pun dijalankan. Gunakan URL "
                "tanpa parameter options/"
                "search_path; schema rehearsal "
                "sudah di-pin oleh harness."
            )

    # Defense in depth: the decoded query, and the raw
    # (percent-encoded) query, must not contain the
    # search_path token at all.
    decoded = raw_query.replace("%3D", "=")

    for candidate in (decoded, raw_query):
        if "search_path" in candidate.lower():
            raise UnsafeMigrationSearchPathError(
                "DATABASE_URL memuat token "
                "'search_path' pada query string "
                "yang dapat mengubah schema efektif "
                "Alembic. Ditolak sebelum DDL "
                "dijalankan."
            )


def options_sets_search_path(options: str) -> bool:
    """True when a PostgreSQL ``options`` string sets
    search_path.

    Recognizes ``-csearch_path=...``, ``-c search_path=...``
    and the token appearing anywhere in the value.
    """
    if "search_path" in options.lower():
        return True

    for name in _OPTIONS_C_REGEX.findall(options):
        if name.lower() == "search_path":
            return True

    return False


def check_migration_search_path(
    database_url: str,
    *,
    owned_schema: str,
    effective_search_path: str,
    effective_current_schema: str,
) -> None:
    """Prove the effective schema matches the owned one.

    Called with values read back from the ACTUAL migration
    connection, immediately before Alembic DDL. Fails
    closed when:

    * the URL carries options/search_path (checked here
      too, so the caller cannot forget);
    * ``current_schema()`` is not exactly the owned
      schema;
    * ``public`` appears anywhere in the effective
      search_path;
    * the owned schema is not the FIRST schema in the
      effective search_path, i.e. it is not the one
      object creation would land in.
    """
    assert_url_has_no_search_path_options(
        database_url
    )

    if (
        effective_current_schema
        != owned_schema
    ):
        raise UnsafeMigrationSearchPathError(
            "current_schema() "
            f"{effective_current_schema!r} != "
            f"schema milik run ini "
            f"{owned_schema!r}. DDL Alembic TIDAK "
            "boleh dijalankan."
        )

    raw = (effective_search_path or "").strip()

    if not raw:
        raise UnsafeMigrationSearchPathError(
            "search_path efektif kosong; schema "
            "efektif tidak dapat dibuktikan. "
            "Ditolak sebelum DDL."
        )

    # A PATH search_path renders quoted; a plain SET
    # renders bare. Normalize both.
    normalized = raw.replace('"', "")

    entries = [
        part.strip()
        for part in normalized.split(",")
        if part.strip()
    ]

    if not entries:
        raise UnsafeMigrationSearchPathError(
            "search_path efektif tidak memuat "
            "schema apa pun. Ditolak sebelum DDL."
        )

    for entry in entries:
        if entry == PUBLIC_SCHEMA_NAME:
            raise UnsafeMigrationSearchPathError(
                "search_path efektif memuat "
                "'public'. Alembic DDL berisiko "
                "menyentuh schema publik. Ditolak "
                "sebelum DDL dijalankan."
            )

    if entries[0] != owned_schema:
        raise UnsafeMigrationSearchPathError(
            "search_path efektif "
            f"{effective_search_path!r} tidak "
            "menempatkan schema milik run ini "
            f"{owned_schema!r} di posisi pertama. "
            "Objek baru berisiko dibuat di schema "
            "lain. Ditolak sebelum DDL."
        )

    if owned_schema not in entries:
        raise UnsafeMigrationSearchPathError(
            "search_path efektif tidak memuat "
            f"schema milik run ini "
            f"{owned_schema!r}. Ditolak sebelum "
            "DDL."
        )


def build_migration_connection_url(
    database_url: str,
    *,
    owned_schema: str,
) -> str:
    """Return a URL that PINS search_path to the owned
    schema, after proving the input URL cannot redirect
    it.

    This helper is MATERIAL, not decoration: it is the URL
    the B09B migration rehearsal actually builds the
    migration connection from
    (:func:`external_migration_connection` is called with
    the result), so the connection handed to Alembic is
    born with the owned ``search_path`` even before the
    explicit session ``SET`` runs.

    The fail-closed check runs FIRST, so a URL carrying
    ``options``/``search_path`` is rejected before a
    pinned URL is ever built. The returned URL sets the
    connection ``options`` to the owned schema, which
    OVERRIDES any ``PGOPTIONS`` environment variable.
    """
    assert_url_has_no_search_path_options(
        database_url
    )

    if not owned_schema:
        raise UnsafeMigrationSearchPathError(
            "owned_schema kosong; URL migration "
            "tidak dapat di-pin. Ditolak."
        )

    if PUBLIC_SCHEMA_NAME == owned_schema:
        raise UnsafeMigrationSearchPathError(
            "owned_schema tidak boleh 'public'."
        )

    parts = urlsplit(database_url)

    options = f"-csearch_path={owned_schema}"

    new_query = urlencode(
        {"options": options}
    )

    return urlunsplit(
        (
            parts.scheme,
            parts.netloc,
            parts.path,
            new_query,
            parts.fragment,
        )
    )


def read_effective_search_path(
    connection: Any,
) -> tuple[str, str]:
    """Read the effective schema from the migration
    connection.

    Returns ``(search_path, current_schema)`` exactly as
    the CASE run reads them:
    ``SHOW search_path`` and
    ``SELECT current_schema()``. Read-only.
    """
    search_path = connection.execute(
        text("SHOW search_path")
    ).scalar()

    current_schema = connection.execute(
        text("SELECT current_schema()")
    ).scalar()

    return (
        ""
        if search_path is None
        else str(search_path),
        ""
        if current_schema is None
        else str(current_schema),
    )


def verify_connection_is_in_owned_schema(
    connection: Any,
    *,
    owned_schema: str,
) -> tuple[str, str]:
    """Prove, over a real connection, that the effective
    schema is the owned one. Raises fail-closed.

    This is the helper the TARGET connection test asserts
    against: it must (a) report the owned schema as
    effective, and (b) refuse when it is not.
    """
    search_path, current_schema = (
        read_effective_search_path(connection)
    )

    # The URL gate is deliberately skipped here: this
    # function's contract is the EFFECTIVE schema read back
    # from the live connection, and the caller is the one
    # that owns URL inspection. Everything else reuses the
    # canonical proof. ``database_url`` is not needed for
    # the effective-schema part, so an empty URL (which
    # trivially carries no options) is passed.
    check_migration_search_path(
        "",
        owned_schema=owned_schema,
        effective_search_path=search_path,
        effective_current_schema=current_schema,
    )

    return search_path, current_schema


__all__ = [
    "BACKEND_PID_QUERY",
    "ConnectionIdentity",
    "EXPECTED_DATABASE_ENV",
    "EXPECTED_HOST_ENV",
    "EXPECTED_PORT_ENV",
    "EXPECTED_SERVER_ADDR_ENV",
    "EXPECTED_USER_ENV",
    "FORBIDDEN_URL_PARAMETER_NAMES",
    "IDENTITY_APP_NAME_A",
    "IDENTITY_APP_NAME_B",
    "IDENTITY_COMPARISON_KEYS",
    "IDENTITY_QUERY",
    "LOOPBACK_ADDRESSES",
    "LOOPBACK_HOSTS",
    "PRODUCTION_DATABASE_NAMES",
    "PUBLIC_SCHEMA_NAME",
    "SCHEMA_PREFIX",
    "SUPPLIED_CONNECTION_ATTRIBUTE",
    "SafeTestIdentity",
    "SameConnectionProof",
    "SchemaOwnership",
    "TEST_FLAG_NAME",
    "UnsafeMigrationSearchPathError",
    "UnsafeSchemaNameError",
    "UnsafeTestDatabaseError",
    "apply_rehearsal_application_name",
    "apply_session_search_path",
    "assert_database_has_no_idle_in_transaction_for",
    "assert_owned_schema_identifier",
    "assert_safe_local_test_database",
    "assert_url_has_no_search_path_options",
    "build_migration_connection_url",
    "check_migration_search_path",
    "close_supplied_connection",
    "connection_identity",
    "expected_server_addresses",
    "external_migration_connection",
    "generate_unique_schema_name",
    "is_private_address",
    "make_pgoptions",
    "normalize_host",
    "options_sets_search_path",
    "quote_schema_identifier",
    "quote_schema_literal",
    "read_effective_search_path",
    "read_int_env",
    "read_str_env",
    "render_identity_report",
    "verify_connection_is_in_owned_schema",
    "verify_same_connection",
]


# ``parse_qsl``/``urlencode``/``urlsplit`` are kept
# imported for callers that need to rebuild a URL with
# extra options without leaking the password.
def with_query_option(
    database_url: str,
    key: str,
    value: str,
) -> str:
    parts = urlsplit(database_url)

    query = dict(parse_qsl(parts.query))

    query[key] = value

    return urlunsplit(
        (
            parts.scheme,
            parts.netloc,
            parts.path,
            urlencode(query),
            parts.fragment,
        )
    )
