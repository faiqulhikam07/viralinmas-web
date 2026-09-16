"""B11 controlled staging reject — exactly-one fixture seeder.

Staging-only. Creates ONE synthetic reject transaction that the staging
transaction worker can claim:

  * transaction ``status`` starts ``pending``
  * exactly one ``TransactionItem`` (one package, exact ID, no fuzzy
    lookup)
  * exactly one ``payment_transaction_reject`` TelegramAction, planned
    and eligible for the staging worker
  * ZERO entitlement (seeding never grants access)

Safety:

  * APP_ENV must be ``staging``
  * the exact configured staging database identity must match
  * production identities are refused
  * the user, the package and the package delivery target must each be
    in the staging allowlists
  * the package must not be retired and must be usable (B14 lifecycle)
  * staging execution must be armed, so a seeded fixture can never be a
    non-executable stuck row

Idempotency: running again with the SAME fixture key creates no second
transaction, item, action or entitlement. The existing fixture is
reported instead.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
from typing import Any

from sqlalchemy import func, select

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.config import settings  # noqa: E402
from app.models import (  # noqa: E402
    PaymentTransaction,
    TelegramAction,
    TransactionItem,
    VipEntitlement,
    VipPackage,
)
from app.services.payment_package_write_service import (  # noqa: E402
    package_is_retired,
    package_usable_access_error,
)
from app.services.payment_transaction_staging_guard import (  # noqa: E402
    CONTROLLED_FIXTURE_IDEMPOTENCY_PREFIX,
    CONTROLLED_FIXTURE_MARKER,
    CONTROLLED_FIXTURE_PREFIX,
    CONTROLLED_FIXTURE_STATUSES,
    CONTROLLED_REJECT_ACTION_TYPE,
    CONTROLLED_REJECT_DECISION,
    StagingIdentityError,
    assert_connected_staging_identity,
    configured_staging_identity,
    csv_values,
    staging_identity_errors,
)


FIXTURE_PREFIX = CONTROLLED_FIXTURE_PREFIX

IDEMPOTENCY_PREFIX = CONTROLLED_FIXTURE_IDEMPOTENCY_PREFIX

STAGING_MARKER = CONTROLLED_FIXTURE_MARKER

#: The transaction is created ``pending``. Refusing to seed for a user who
#: already has an active transaction is a separate, narrower check.
ACTIVE_STATUSES = ("pending", "processing")


class StagingSeedError(RuntimeError):
    """Raised when a staging reject fixture may not be created."""


def fixture_transaction_code(fixture_key: str) -> str:
    return f"{FIXTURE_PREFIX}{fixture_key.strip()}"


def fixture_idempotency_key(fixture_key: str) -> str:
    return f"{IDEMPOTENCY_PREFIX}{fixture_key.strip()}"


def _render_url(engine_url: Any) -> str:
    render = getattr(engine_url, "render_as_string", None)
    if callable(render):
        return str(render(hide_password=False))
    return str(engine_url)


def assert_staging_seed_context(
    *,
    settings_obj: Any,
    engine_url: Any,
    user_id: int,
    package_id: int,
) -> None:
    """Identity, arming and allowlist gates. Touches NO database row.

    This MUST run before the target package is read, so an unsafe
    environment is refused without ever querying the server.
    """
    expected = configured_staging_identity(settings_obj)

    identity_errors = staging_identity_errors(
        app_env=getattr(settings_obj, "app_env", None),
        database_url=_render_url(engine_url),
        expected_database=expected.database,
        expected_host=expected.host,
        expected_port=expected.port,
        expected_user=expected.user,
        production_database=getattr(
            settings_obj, "payment_import_production_database", ""
        ),
    )
    if identity_errors:
        raise StagingIdentityError(
            "Unsafe staging environment:\n- " + "\n- ".join(identity_errors)
        )

    issues: list[str] = []

    if getattr(settings_obj, "telegram_live_execution", False) is not True:
        issues.append("TELEGRAM_LIVE_EXECUTION must be true to seed staging.")
    if (
        getattr(
            settings_obj,
            "telegram_transaction_staging_execution_enabled",
            False,
        )
        is not True
    ):
        issues.append(
            "TELEGRAM_TRANSACTION_STAGING_EXECUTION_ENABLED must be true "
            "to seed staging."
        )

    token = getattr(settings_obj, "telegram_payment_bot_token", None)
    if token is None or not str(token.get_secret_value()).strip():
        issues.append("TELEGRAM_PAYMENT_BOT_TOKEN is missing.")
    if int(
        getattr(
            settings_obj,
            "telegram_transaction_staging_expected_bot_id",
            0,
        )
        or 0
    ) <= 0:
        issues.append(
            "TELEGRAM_TRANSACTION_STAGING_EXPECTED_BOT_ID must be > 0."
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

    if str(user_id) not in allowed_users:
        issues.append("User is not in TELEGRAM_TRANSACTION_STAGING_USER_IDS.")
    if str(package_id) not in allowed_packages:
        issues.append(
            "Package is not in TELEGRAM_TRANSACTION_STAGING_PACKAGE_IDS."
        )

    # The canonical staging contract arms an action only when live
    # execution and the staging opt-in are both on. Seeding a fixture
    # that the worker would refuse is never useful.
    canonical_execution_enabled = bool(
        getattr(settings_obj, "app_env", None) == "staging"
        and getattr(settings_obj, "telegram_live_execution", False) is True
        and getattr(
            settings_obj,
            "telegram_transaction_staging_execution_enabled",
            False,
        )
        is True
    )
    if not canonical_execution_enabled:
        issues.append("Canonical staging execution contract is not armed.")

    if issues:
        raise StagingSeedError(
            "Staging reject fixture refused:\n- " + "\n- ".join(issues)
        )


def assert_staging_package_allowed(
    *,
    settings_obj: Any,
    package: Any,
) -> None:
    """Package usability and delivery target gates. Touches NO database row."""
    issues: list[str] = []

    allowed_chats = csv_values(
        getattr(settings_obj, "telegram_transaction_staging_chat_ids", "")
    )
    allowed_links = csv_values(
        getattr(settings_obj, "telegram_transaction_staging_static_links", "")
    )

    if package_is_retired(package):
        issues.append("Package is retired.")
    usability_error = package_usable_access_error(package)
    if usability_error:
        issues.append(usability_error)
    static_link = str(getattr(package, "link", "") or "").strip()
    if static_link:
        if static_link not in allowed_links:
            issues.append(
                "Package static link is not in "
                "TELEGRAM_TRANSACTION_STAGING_STATIC_LINKS."
            )
    else:
        group_id = getattr(package, "group_id", None)
        if group_id is None or int(group_id) == 0:
            issues.append("Package has no static link or group_id.")
        elif str(int(group_id)) not in allowed_chats:
            issues.append(
                "Package group is not in "
                "TELEGRAM_TRANSACTION_STAGING_CHAT_IDS."
            )

    if issues:
        raise StagingSeedError(
            "Staging reject fixture refused:\n- " + "\n- ".join(issues)
        )


def assert_staging_seed_allowed(
    *,
    settings_obj: Any,
    engine_url: Any,
    user_id: int,
    package_id: int,
    package: Any | None = None,
) -> None:
    """All non-mutating safety gates for seeding. Reads nothing."""
    assert_staging_seed_context(
        settings_obj=settings_obj,
        engine_url=engine_url,
        user_id=user_id,
        package_id=package_id,
    )

    if package is not None:
        assert_staging_package_allowed(
            settings_obj=settings_obj,
            package=package,
        )


def _fail(invariants: list[str]) -> None:
    raise StagingSeedError(
        "Existing staging fixture is not intact; refused:\n- "
        + "\n- ".join(invariants)
    )


def validate_existing_staging_reject_fixture(
    db: Any,
    *,
    transaction: Any,
    fixture_key: str,
    user_id: int,
    package_id: int,
) -> dict[str, Any]:
    """Fully validate a fixture already carrying this fixture key.

    Idempotency is only meaningful when the existing rows are provably
    the SAME controlled fixture. A partial previous seeder run, a
    hand-edited row or a duplicated action must never be reported as
    ``created=False`` success: it is refused, and nothing is written.
    """
    key = fixture_key.strip()
    expected_code = fixture_transaction_code(key)
    expected_idempotency_key = fixture_idempotency_key(key)

    failures: list[str] = []

    if (transaction.transaction_code or "").strip() != expected_code:
        failures.append("transaction_code_prefix")

    if int(transaction.user_id or 0) != int(user_id):
        failures.append("transaction_user_match")

    if (transaction.status or "") not in CONTROLLED_FIXTURE_STATUSES:
        failures.append("transaction_status_lifecycle")

    items = list(
        db.scalars(
            select(TransactionItem).where(
                TransactionItem.transaction_code == expected_code
            )
        ).all()
    )

    if len(items) != 1:
        failures.append("single_transaction_item")
    elif int(items[0].package_id) != int(package_id):
        failures.append("item_package_match")

    # Deliberately NOT filtered by action_type: a fixture whose action was
    # retyped elsewhere must be detected, not silently missed.
    actions = list(
        db.scalars(
            select(TelegramAction).where(
                TelegramAction.payload.contains(
                    {"transaction_id": int(transaction.id)}
                )
            )
        ).all()
    )

    if len(actions) != 1:
        failures.append("single_reject_action")

    action = actions[0] if len(actions) == 1 else None

    if action is not None:
        if action.idempotency_key != expected_idempotency_key:
            failures.append("action_idempotency_key")
        if action.action_type != CONTROLLED_REJECT_ACTION_TYPE:
            failures.append("action_type_reject")
        if action.bot_key != "payment":
            failures.append("action_bot_key_payment")
        if int(action.user_id) != int(transaction.user_id):
            failures.append("action_user_match")

        payload = dict(action.payload or {})

        if int(payload.get("transaction_id") or 0) != int(transaction.id):
            failures.append("payload_transaction_id")
        if (payload.get("transaction_code") or "").strip() != expected_code:
            failures.append("payload_transaction_code")

        payload_package_ids = {int(value) for value in payload.get("package_ids") or []}
        if payload_package_ids != {int(package_id)}:
            failures.append("payload_package_ids")

        if payload.get("environment") != "staging":
            failures.append("payload_environment_staging")
        if payload.get("staging_target_validated") is not True:
            failures.append("payload_staging_target_validated")
        if payload.get("worker_ready") is not True:
            failures.append("payload_worker_ready")
        if payload.get("decision") != CONTROLLED_REJECT_DECISION:
            failures.append("payload_decision_reject")
        if (payload.get(CONTROLLED_FIXTURE_MARKER) or "").strip() != key:
            failures.append("payload_fixture_marker")

    entitlement_count = int(
        db.scalar(
            select(func.count())
            .select_from(VipEntitlement)
            .where(
                VipEntitlement.user_id == int(transaction.user_id),
                VipEntitlement.package_id == int(package_id),
            )
        )
        or 0
    )
    if entitlement_count != 0:
        failures.append("entitlement_absent")

    if failures:
        _fail(failures)

    return {
        "created": False,
        "transaction_id": int(transaction.id),
        "transaction_code": expected_code,
        "transaction_status": transaction.status,
        "action_id": int(action.id) if action is not None else None,
        "action_status": action.status if action is not None else None,
        "package_id": int(package_id),
        "user_id": int(user_id),
    }


def seed_staging_reject_fixture(
    *,
    db: Any,
    settings_obj: Any,
    engine_url: Any,
    user_id: int,
    package_id: int,
    fixture_key: str,
) -> dict[str, Any]:
    """Create (or reuse) exactly one synthetic staging reject fixture."""
    key = fixture_key.strip()
    if not key:
        raise StagingSeedError("fixture_key must not be empty.")

    code = fixture_transaction_code(key)
    idempotency_key = fixture_idempotency_key(key)

    # Fail closed BEFORE touching the server: the identity, arming and
    # allowlist gates must all pass first, so an unsafe environment never
    # issues a query at all.
    assert_staging_seed_context(
        settings_obj=settings_obj,
        engine_url=engine_url,
        user_id=user_id,
        package_id=package_id,
    )

    # The URL only states intent. Prove what was actually reached before
    # reading or writing anything.
    expected_connected = configured_staging_identity(settings_obj)

    assert_connected_staging_identity(
        db.connection(),
        expected_database=expected_connected.database,
        expected_user=expected_connected.user,
    )

    package = db.get(VipPackage, package_id)

    if package is None:
        raise StagingSeedError(f"Package #{package_id} was not found.")

    assert_staging_package_allowed(
        settings_obj=settings_obj,
        package=package,
    )

    existing = db.scalar(
        select(PaymentTransaction).where(
            PaymentTransaction.transaction_code == code
        )
    )

    if existing is not None:
        # Never report success for a fixture that is not provably intact.
        return validate_existing_staging_reject_fixture(
            db,
            transaction=existing,
            fixture_key=key,
            user_id=user_id,
            package_id=package_id,
        )

    conflicting = db.scalar(
        select(PaymentTransaction).where(
            PaymentTransaction.user_id == user_id,
            PaymentTransaction.status.in_(ACTIVE_STATUSES),
        )
    )
    if conflicting is not None:
        raise StagingSeedError(
            f"User {user_id} already has active transaction "
            f"#{conflicting.id}; refusing to seed."
        )

    transaction = PaymentTransaction(
        user_id=user_id,
        package_type="single",
        package_label="B11 Staging Reject",
        harga_bayar=int(getattr(package, "harga", 0) or 0),
        promo_used=None,
        status="pending",
        transaction_code=code,
        source="b11_staging_seed",
        created_by=None,
    )
    db.add(transaction)
    db.flush()

    db.add(
        TransactionItem(
            transaction_code=code,
            package_id=int(package_id),
            package_name_snapshot=str(getattr(package, "nama", "") or "B11"),
            package_price_snapshot=int(getattr(package, "harga", 0) or 0),
        )
    )
    db.flush()

    action = TelegramAction(
        action_type="payment_transaction_reject",
        bot_key="payment",
        user_id=user_id,
        chat_id=None,
        status="planned",
        attempt_count=0,
        idempotency_key=idempotency_key,
        payload={
            "contract_version": 2,
            "transaction_id": int(transaction.id),
            "transaction_code": code,
            "decision": "reject",
            "reason": "B11 controlled staging reject",
            "package_type": "single",
            "package_ids": [int(package_id)],
            "environment": "staging",
            "execution_enabled": True,
            "staging_target_validated": True,
            "worker_ready": True,
            "requested_via": "b11_staging_seed",
            STAGING_MARKER: key,
        },
        created_by=None,
    )
    db.add(action)
    db.flush()
    db.commit()

    return {
        "created": True,
        "transaction_id": int(transaction.id),
        "transaction_code": code,
        "transaction_status": "pending",
        "action_id": int(action.id),
        "action_status": "planned",
        "package_id": int(package_id),
        "user_id": int(user_id),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Seed exactly one B11 staging controlled reject fixture. "
            "No Telegram request."
        )
    )
    parser.add_argument("--user-id", type=int, required=True)
    parser.add_argument("--package-id", type=int, required=True)
    parser.add_argument("--fixture-key", default="one")
    return parser.parse_args()


def main() -> None:
    from app.db.session import SessionLocal, engine

    args = parse_args()

    try:
        with SessionLocal() as db:
            result = seed_staging_reject_fixture(
                db=db,
                settings_obj=settings,
                engine_url=engine.url,
                user_id=args.user_id,
                package_id=args.package_id,
                fixture_key=args.fixture_key,
            )
    except (StagingSeedError, StagingIdentityError) as exc:
        print("=== B11 STAGING REJECT FIXTURE ===")
        print(f"REFUSED: {exc}")
        raise SystemExit(2) from exc

    print("=== B11 STAGING REJECT FIXTURE ===")
    print(f"CREATED          : {result['created']}")
    print(f"TRANSACTION_CODE : {result['transaction_code']}")
    print(f"TRANSACTION_ID   : {result['transaction_id']}")
    print(f"TRANSACTION_STATE: {result['transaction_status']}")
    print(f"ACTION_ID        : {result['action_id']}")
    print(f"ACTION_STATE     : {result['action_status']}")
    print("TELEGRAM_API     : NOT CALLED")


if __name__ == "__main__":
    main()
