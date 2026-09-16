"""Shared fail-closed staging identity guard.

Used by the B11 staging execution pack scripts (preflight, seeder,
verifier). This module performs NO Telegram request and NO write: it only
proves that the process is talking to the exact, explicitly configured
staging database and refuses production identities.

The staging database identity comes from the CONTROLLED TRANSACTION
STAGING settings (``telegram_transaction_staging_db_*``), never from the
payment-import / migration rehearsal settings
(``payment_import_staging_*``). The two look alike but belong to
different domains, and B11 controlled Telegram staging must be able to
move without dragging import staging along.
"""

from __future__ import annotations

from dataclasses import dataclass
import ipaddress
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import URL, make_url


STAGING_ENV_VALUE = "staging"

# ---- controlled B11 staging reject fixture contract ----
#
# Declared once, imported by the seeder, the verifier and the tests so the
# three can never drift apart about what a controlled fixture looks like.

CONTROLLED_FIXTURE_PREFIX = "B11-STAGING-REJECT-"

CONTROLLED_FIXTURE_IDEMPOTENCY_PREFIX = "b11-staging:reject:"

CONTROLLED_FIXTURE_MARKER = "b11_staging_fixture"

CONTROLLED_REJECT_ACTION_TYPE = "payment_transaction_reject"

CONTROLLED_REJECT_DECISION = "reject"

CONTROLLED_FIXTURE_BOT_KEY = "payment"

#: Transaction states a controlled reject fixture may legitimately be in.
#:
#: ``pending``   seeded, not yet claimed
#: ``processing`` claimed by the worker
#: ``rejected``  finalised by the controlled reject
#:
#: ``approved`` and any other terminal state mean the fixture was driven
#: somewhere a reject fixture must never go, so it is refused.
CONTROLLED_FIXTURE_STATUSES = frozenset(
    {"pending", "processing", "rejected"}
)

#: Database names that must never be treated as staging, even if stated.
PRODUCTION_DATABASE_NAMES = frozenset(
    {
        "viralinmas",
        "viralinmas_production",
        "viralinmas_prod",
        "production",
        "prod",
        "postgres",
        "template0",
        "template1",
    }
)


class StagingIdentityError(RuntimeError):
    """Raised when the runtime is not the configured staging database."""


def csv_values(raw: str | None) -> set[str]:
    """Parse a comma separated allowlist exactly as the worker does."""
    return {value.strip() for value in str(raw or "").split(",") if value.strip()}


@dataclass(frozen=True)
class ExpectedStagingIdentity:
    """Configured controlled-staging identity. Never a password."""

    database: str
    host: str
    port: int
    user: str


def configured_staging_identity(settings_obj: Any) -> ExpectedStagingIdentity:
    """The controlled transaction staging identity, from its OWN settings.

    Reads ``telegram_transaction_staging_db_*`` and nothing else. Every
    staging caller goes through here so there is exactly one place that
    decides which database "B11 staging" means, and no path can drift
    back onto the payment-import settings.

    Missing values stay empty/zero and therefore fail closed downstream:
    nothing here defaults to localhost or to any port.
    """
    return ExpectedStagingIdentity(
        database=str(
            getattr(settings_obj, "telegram_transaction_staging_db_name", "")
            or ""
        ),
        host=str(
            getattr(settings_obj, "telegram_transaction_staging_db_host", "")
            or ""
        ),
        port=int(
            getattr(settings_obj, "telegram_transaction_staging_db_port", 0)
            or 0
        ),
        user=str(
            getattr(settings_obj, "telegram_transaction_staging_db_user", "")
            or ""
        ),
    )


@dataclass(frozen=True)
class StagingIdentity:
    """Verified staging identity. Never contains a password."""

    driver: str
    host: str
    port: int
    database: str
    user: str

    def describe(self) -> str:
        return "\n".join(
            [
                "STAGING DATABASE IDENTITY",
                f"  driver   : {self.driver}",
                f"  host     : {self.host}",
                f"  port     : {self.port}",
                f"  database : {self.database}",
                f"  user     : {self.user}",
                "  password : <redacted>",
            ]
        )


def staging_identity_errors(
    *,
    app_env: str | None,
    database_url: str,
    expected_database: str,
    expected_host: str,
    expected_port: int,
    expected_user: str,
    production_database: str = "",
) -> list[str]:
    """Every identity violation for the staging pack.

    An empty list means the runtime is the exact configured staging
    database and is not a production identity.
    """
    errors: list[str] = []

    if app_env != STAGING_ENV_VALUE:
        errors.append(
            f"APP_ENV must be exactly '{STAGING_ENV_VALUE}'."
        )

    database = (expected_database or "").strip()
    host = (expected_host or "").strip()
    user = (expected_user or "").strip()

    if not database or not host or not user or int(expected_port or 0) <= 0:
        errors.append(
            "Exact staging database identity is not configured "
            "(database, host, port, user must all be stated)."
        )

    try:
        url: URL = make_url(database_url)
    except Exception:
        return errors + ["DATABASE_URL is not a valid URL."]

    if not str(url.drivername or "").startswith("postgresql"):
        errors.append("DATABASE_URL dialect must be PostgreSQL.")

    if url.port is None:
        errors.append(
            "DATABASE_URL must state the staging port explicitly."
        )
    elif int(expected_port or 0) > 0 and url.port != int(expected_port):
        errors.append(
            f"DATABASE_URL port must be exactly {int(expected_port)}, "
            f"got {url.port}."
        )

    if database and str(url.database or "") != database:
        errors.append(
            f"DATABASE_URL database must be {database}."
        )

    if host and str(url.host or "") != host:
        errors.append(
            f"DATABASE_URL host must be {host}."
        )

    if user and str(url.username or "") != user:
        errors.append(
            f"DATABASE_URL username must be {user}."
        )

    resolved_database = str(url.database or "").strip().lower()

    if resolved_database in PRODUCTION_DATABASE_NAMES:
        errors.append(
            f"Database {url.database!r} is a production identity; refused."
        )

    production = (production_database or "").strip().lower()

    if production and resolved_database == production:
        errors.append(
            "DATABASE_URL points at the configured production database; "
            "refused."
        )

    return errors


def assert_staging_identity(
    *,
    app_env: str | None,
    database_url: str,
    expected_database: str,
    expected_host: str,
    expected_port: int,
    expected_user: str,
    production_database: str = "",
) -> StagingIdentity:
    """Fail closed unless this is the exact configured staging database."""
    errors = staging_identity_errors(
        app_env=app_env,
        database_url=database_url,
        expected_database=expected_database,
        expected_host=expected_host,
        expected_port=expected_port,
        expected_user=expected_user,
        production_database=production_database,
    )

    if errors:
        raise StagingIdentityError(
            "Unsafe staging environment:\n- " + "\n- ".join(errors)
        )

    url = make_url(database_url)

    return StagingIdentity(
        driver=str(url.drivername),
        host=str(url.host),
        port=int(url.port),
        database=str(url.database),
        user=str(url.username),
    )


# =====================================================
# CONNECTED IDENTITY (what the server actually reports)
# =====================================================

#: Identity the SERVER itself reports for the live connection.
#:
#: Ports are read for reporting only and are NEVER compared against the
#: host side port of ``DATABASE_URL``: a container published on a
#: loopback host port reports its INTERNAL 5432 here, so comparing them
#: would reject a legitimate Docker/NAT setup.
CONNECTED_IDENTITY_SQL = (
    "SELECT "
    "current_database() AS db_name, "
    "current_user AS db_user, "
    "inet_server_addr()::text AS server_addr, "
    "inet_server_port() AS server_port, "
    "current_setting('port') AS setting_port"
)


@dataclass(frozen=True)
class ConnectedStagingIdentity:
    """Identity proven by the server for the live connection."""

    database: str
    user: str
    server_address: str | None
    server_port: int | None
    setting_port: int | None

    def describe(self) -> str:
        return "\n".join(
            [
                "CONNECTED STAGING IDENTITY",
                f"  database      : {self.database}",
                f"  user          : {self.user}",
                f"  server address: {self.server_address or '<none>'}",
                (
                    "  server port   : "
                    f"{self.server_port if self.server_port is not None else '<none>'}"
                ),
            ]
        )


def _is_globally_routable(value: str | None) -> bool:
    """True only for a public/global address.

    Loopback, RFC1918 and container-private addresses all return False,
    so a Docker port mapping is accepted while a genuinely remote public
    server is not.
    """
    if value is None or not str(value).strip():
        return False

    try:
        return ipaddress.ip_address(str(value).strip()).is_global
    except ValueError:
        return False


def read_connected_identity(connection: Any) -> ConnectedStagingIdentity:
    """Ask the server who it actually is. One read-only round trip."""
    row = dict(connection.execute(text(CONNECTED_IDENTITY_SQL)).mappings().one())

    def _optional_int(value: Any) -> int | None:
        if value is None:
            return None
        try:
            return int(value)
        except (TypeError, ValueError):
            return None

    address = row.get("server_addr")

    return ConnectedStagingIdentity(
        database=str(row.get("db_name") or ""),
        user=str(row.get("db_user") or ""),
        server_address=None if address is None else str(address),
        server_port=_optional_int(row.get("server_port")),
        setting_port=_optional_int(row.get("setting_port")),
    )


def assert_connected_staging_identity(
    connection: Any,
    *,
    expected_database: str,
    expected_user: str,
) -> ConnectedStagingIdentity:
    """Prove the ACTUAL connection, not just the configured URL.

    A parsed ``DATABASE_URL`` proves intent. This proves what was
    reached: the server must report the configured database and user, and
    must not expose a globally routable address.
    """
    identity = read_connected_identity(connection)

    errors: list[str] = []

    database = (expected_database or "").strip()
    user = (expected_user or "").strip()

    if not database:
        errors.append("Expected staging database is not configured.")
    elif identity.database != database:
        errors.append(
            "Connected database "
            f"{identity.database!r} != configured staging database "
            f"{database!r}."
        )

    if not user:
        errors.append("Expected staging user is not configured.")
    elif identity.user != user:
        errors.append(
            f"Connected user {identity.user!r} != configured "
            f"staging user {user!r}."
        )

    if _is_globally_routable(identity.server_address):
        errors.append(
            "Connected server address "
            f"{identity.server_address!r} is globally routable; "
            "refused."
        )

    if errors:
        raise StagingIdentityError(
            "Connected database identity mismatch:\n- "
            + "\n- ".join(errors)
        )

    return identity
