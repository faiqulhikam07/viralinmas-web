"""B11 controlled staging reject — fail-closed preflight.

Default behaviour:

  * ZERO Telegram request (no client is ever constructed)
  * ZERO database mutation (reads only)

It proves the staging execution pack is configured before an OWNER
seeds or executes anything:

  * APP_ENV is exactly ``staging``
  * DATABASE_URL is PostgreSQL, carries an explicit host/port/database/
    user, matches the configured staging identity exactly, and is not a
    production identity
  * required configuration is present and valid
  * allowlisted target packages are usable and their delivery target is
    covered by the staging chat/static-link allowlist

Secrets are never rendered: no bot token, no database password and no
credential bearing DATABASE_URL appears in the output. Only
PRESENT/MISSING/VALID/INVALID is reported.

Exit code is non-zero when any required check fails.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from pathlib import Path
import sys
from typing import Any, Callable, Sequence

from sqlalchemy import select

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.config import settings  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.models import VipPackage  # noqa: E402
from app.services.payment_package_write_service import (  # noqa: E402
    package_is_retired,
    package_usable_access_error,
)
from app.services.payment_transaction_staging_guard import (  # noqa: E402
    StagingIdentityError,
    assert_connected_staging_identity,
    configured_staging_identity,
    csv_values,
    staging_identity_errors,
)


PRESENT = "PRESENT"
MISSING = "MISSING"
VALID = "VALID"
INVALID = "INVALID"


@dataclass
class PreflightReport:
    """Secret-free preflight result."""

    checks: list[tuple[str, str]] = field(default_factory=list)
    failures: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.failures

    def add(self, label: str, status: str) -> None:
        self.checks.append((label, status))

    def fail(self, label: str, status: str, reason: str) -> None:
        self.add(label, status)
        self.failures.append(f"{label}: {reason}")

    def render(self) -> str:
        lines = [f"{label}: {status}" for label, status in self.checks]
        if self.failures:
            lines.append("")
            lines.append("FAILURES:")
            lines.extend(f"- {reason}" for reason in self.failures)
        lines.append("")
        lines.append(f"VERDICT: {'PASS' if self.ok else 'FAIL'}")
        return "\n".join(lines)


def _render_url(engine_url: Any) -> str:
    """Render an engine URL. Never printed; used for identity checks only."""
    render = getattr(engine_url, "render_as_string", None)
    if callable(render):
        return str(render(hide_password=False))
    return str(engine_url)


def _delivery_target_errors(
    package: Any,
    *,
    allowed_chats: set[str],
    allowed_links: set[str],
) -> list[str]:
    static_link = str(getattr(package, "link", "") or "").strip()

    if static_link:
        if static_link not in allowed_links:
            return [
                f"Package #{package.id} static link is not in "
                "TELEGRAM_TRANSACTION_STAGING_STATIC_LINKS."
            ]
        return []

    group_id = getattr(package, "group_id", None)

    if group_id is None or int(group_id) == 0:
        return [f"Package #{package.id} has no static link or group_id."]

    if str(int(group_id)) not in allowed_chats:
        return [
            f"Package #{package.id} group is not in "
            "TELEGRAM_TRANSACTION_STAGING_CHAT_IDS."
        ]

    return []


def evaluate_staging_preflight(
    *,
    settings_obj: Any,
    engine_url: Any,
    identity_prover: Callable[[], Any] | None = None,
    package_loader: Callable[[list[int]], Sequence[Any]] | None = None,
) -> PreflightReport:
    """Evaluate the staging pack configuration. Reads only.

    ``identity_prover`` must prove the ACTUAL connected database. When it
    is absent the check fails closed rather than being skipped.
    """
    report = PreflightReport()

    app_env = getattr(settings_obj, "app_env", None)
    if app_env != "staging":
        report.fail(
            "APP_ENV",
            INVALID,
            f"APP_ENV must be exactly 'staging', got {app_env!r}.",
        )
    else:
        report.add("APP_ENV", VALID)

    expected = configured_staging_identity(settings_obj)

    identity_errors = staging_identity_errors(
        app_env=app_env,
        database_url=_render_url(engine_url),
        expected_database=expected.database,
        expected_host=expected.host,
        expected_port=expected.port,
        expected_user=expected.user,
        production_database=getattr(
            settings_obj, "payment_import_production_database", ""
        ),
    )

    # APP_ENV is reported on its own line; keep it out of the DATABASE
    # reason so a failure names one cause per invariant.
    database_errors = [
        error for error in identity_errors if not error.startswith("APP_ENV")
    ]

    if database_errors:
        report.fail(
            "DATABASE",
            INVALID,
            "DATABASE_URL is not the exact configured staging identity: "
            + " ".join(database_errors),
        )
    elif identity_errors:
        report.add("DATABASE", "NOT EVALUATED")
    else:
        report.add("DATABASE", "VALID staging identity")

    if identity_errors:
        # An unproven URL identity means no connection may be opened, so
        # the connected identity cannot be evaluated either.
        report.add("CONNECTED_DB", "NOT EVALUATED")
    elif identity_prover is None:
        report.fail(
            "CONNECTED_DB",
            INVALID,
            "Connected database identity was not proven.",
        )
        return report
    else:
        try:
            identity_prover()
        except StagingIdentityError as exc:
            report.fail(
                "CONNECTED_DB",
                INVALID,
                f"Connected database identity mismatch: {exc}",
            )
            return report
        except Exception:
            report.fail(
                "CONNECTED_DB",
                INVALID,
                "Connected database identity could not be read.",
            )
            return report
        report.add("CONNECTED_DB", VALID)

    token = getattr(settings_obj, "telegram_payment_bot_token", None)
    token_present = bool(
        token is not None and str(token.get_secret_value()).strip()
    )
    if not token_present:
        report.fail(
            "BOT_TOKEN", MISSING, "TELEGRAM_PAYMENT_BOT_TOKEN is missing."
        )
    else:
        report.add("BOT_TOKEN", PRESENT)

    expected_bot_id = int(
        getattr(
            settings_obj,
            "telegram_transaction_staging_expected_bot_id",
            0,
        )
        or 0
    )
    if expected_bot_id <= 0:
        report.fail(
            "EXPECTED_BOT_ID",
            INVALID,
            "TELEGRAM_TRANSACTION_STAGING_EXPECTED_BOT_ID must be > 0.",
        )
    else:
        report.add("EXPECTED_BOT_ID", VALID)

    report.add(
        "LIVE_EXECUTION",
        str(bool(getattr(settings_obj, "telegram_live_execution", False))).lower(),
    )
    report.add(
        "STAGING_EXECUTION_ENABLED",
        str(
            bool(
                getattr(
                    settings_obj,
                    "telegram_transaction_staging_execution_enabled",
                    False,
                )
            )
        ).lower(),
    )

    allowed_users = csv_values(
        getattr(settings_obj, "telegram_transaction_staging_user_ids", "")
    )
    allowed_packages = csv_values(
        getattr(settings_obj, "telegram_transaction_staging_package_ids", "")
    )
    allowed_chats = csv_values(
        getattr(settings_obj, "telegram_transaction_staging_chat_ids", "")
    )
    allowed_links = csv_values(
        getattr(settings_obj, "telegram_transaction_staging_static_links", "")
    )

    if not allowed_users:
        report.fail(
            "USER_ALLOWLIST",
            MISSING,
            "TELEGRAM_TRANSACTION_STAGING_USER_IDS is empty.",
        )
    else:
        report.add("USER_ALLOWLIST", PRESENT)

    if not allowed_packages:
        report.fail(
            "PACKAGE_ALLOWLIST",
            MISSING,
            "TELEGRAM_TRANSACTION_STAGING_PACKAGE_IDS is empty.",
        )
        report.add("CHAT_ALLOWLIST", PRESENT if allowed_chats else MISSING)
        report.add(
            "STATIC_LINK_ALLOWLIST", PRESENT if allowed_links else MISSING
        )
        return report

    report.add("PACKAGE_ALLOWLIST", PRESENT)
    report.add("CHAT_ALLOWLIST", PRESENT if allowed_chats else MISSING)
    report.add("STATIC_LINK_ALLOWLIST", PRESENT if allowed_links else MISSING)

    try:
        package_ids = sorted({int(value) for value in allowed_packages})
    except ValueError:
        report.fail(
            "TARGET_PACKAGES",
            INVALID,
            "TELEGRAM_TRANSACTION_STAGING_PACKAGE_IDS must be integers.",
        )
        return report

    packages: Sequence[Any] | None = None
    if package_loader is not None:
        try:
            packages = package_loader(package_ids)
        except Exception:
            report.fail(
                "TARGET_PACKAGES",
                INVALID,
                "Allowlisted staging packages could not be read.",
            )
            return report

    if packages is None:
        report.fail(
            "TARGET_PACKAGES",
            INVALID,
            "Allowlisted staging packages were not resolved; delivery "
            "target coverage cannot be proven.",
        )
        return report

    resolved = {int(package.id): package for package in packages}
    package_errors: list[str] = []

    for package_id in package_ids:
        package = resolved.get(package_id)
        if package is None:
            package_errors.append(f"Package #{package_id} was not found.")
            continue
        if package_is_retired(package):
            package_errors.append(f"Package #{package_id} is retired.")
            continue
        usability_error = package_usable_access_error(package)
        if usability_error:
            package_errors.append(f"Package #{package_id}: {usability_error}")
            continue
        package_errors.extend(
            _delivery_target_errors(
                package,
                allowed_chats=allowed_chats,
                allowed_links=allowed_links,
            )
        )

    if package_errors:
        report.fail("TARGET_PACKAGES", INVALID, " ".join(package_errors))
    else:
        report.add("TARGET_PACKAGES", VALID)

    return report


def _prove_connected_identity() -> Any:
    expected = configured_staging_identity(settings)
    with engine.connect() as connection:
        return assert_connected_staging_identity(
            connection,
            expected_database=expected.database,
            expected_user=expected.user,
        )


def _load_packages(package_ids: list[int]) -> Sequence[Any]:
    with SessionLocal() as db:
        return list(
            db.scalars(
                select(VipPackage).where(VipPackage.id.in_(package_ids))
            ).all()
        )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "B11 staging reject preflight. Read-only, fail-closed, "
            "no Telegram request."
        )
    )
    return parser.parse_args()


def main() -> None:
    parse_args()

    report = evaluate_staging_preflight(
        settings_obj=settings,
        engine_url=engine.url,
        identity_prover=_prove_connected_identity,
        package_loader=_load_packages,
    )

    print("=== B11 STAGING PREFLIGHT ===")
    print(report.render())

    if not report.ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
