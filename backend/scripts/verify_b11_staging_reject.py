"""B11 controlled staging reject — read-only exit-gate verifier.

Never sends a Telegram request. Verifies the five exit-gate invariants
for ONE controlled fixture:

  1. ``transaction_rejected``            transaction status is rejected
  2. ``reject_action_completed``         the reject action is completed
  3. ``reject_finalize_audit_exactly_once``
                                         canonical reject.finalize audit
                                         exists exactly once
  4. ``entitlement_absent``              zero entitlement was created by
                                         this controlled reject
  5. ``reject_action_not_reclaimable``   the action carries no reclaimable
                                         delivery state

Output is machine clear: ``PASS`` or ``FAIL`` with the exact invariant
names. The exit code is non-zero when any invariant fails.

Only the controlled fixture's own rows are read; unrelated user data is
never rendered.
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

from app.core.config import settings as app_settings  # noqa: E402
from app.models import (  # noqa: E402
    AuditLog,
    PaymentTransaction,
    TelegramAction,
    TransactionItem,
    VipEntitlement,
)
from app.services.payment_transaction_staging_guard import (  # noqa: E402
    CONTROLLED_FIXTURE_MARKER,
    CONTROLLED_FIXTURE_PREFIX,
    CONTROLLED_REJECT_ACTION_TYPE,
    CONTROLLED_REJECT_DECISION,
    StagingIdentityError,
    assert_connected_staging_identity,
    assert_staging_identity,
    configured_staging_identity,
)


REJECT_ACTION_TYPE = CONTROLLED_REJECT_ACTION_TYPE

REJECT_FINALIZE_AUDIT = "payment.transaction.reject.finalize"


class StagingVerifyError(RuntimeError):
    """Raised when the controlled fixture cannot be located."""


def _reject_actions(db: Any, transaction_id: int) -> list[Any]:
    return list(
        db.scalars(
            select(TelegramAction).where(
                TelegramAction.action_type == REJECT_ACTION_TYPE,
                TelegramAction.payload.contains(
                    {"transaction_id": int(transaction_id)}
                ),
            )
        ).all()
    )


def _finalize_audit_count(db: Any, transaction_id: int) -> int:
    return int(
        db.scalar(
            select(func.count())
            .select_from(AuditLog)
            .where(
                AuditLog.action == REJECT_FINALIZE_AUDIT,
                AuditLog.resource_type == "payment_transaction",
                AuditLog.resource_id == str(transaction_id),
            )
        )
        or 0
    )


def _entitlement_count(db: Any, transaction: Any) -> int:
    package_ids = [
        int(row)
        for row in db.scalars(
            select(TransactionItem.package_id).where(
                TransactionItem.transaction_code
                == transaction.transaction_code
            )
        ).all()
    ]
    if not package_ids:
        return 0

    return int(
        db.scalar(
            select(func.count())
            .select_from(VipEntitlement)
            .where(
                VipEntitlement.user_id == int(transaction.user_id),
                VipEntitlement.package_id.in_(package_ids),
            )
        )
        or 0
    )


def _load_transaction(
    db: Any,
    *,
    transaction_id: int | None,
    transaction_code: str | None,
) -> Any:
    if transaction_id is not None:
        transaction = db.get(PaymentTransaction, int(transaction_id))
    elif transaction_code:
        transaction = db.scalar(
            select(PaymentTransaction).where(
                PaymentTransaction.transaction_code == transaction_code.strip()
            )
        )
    else:
        raise StagingVerifyError(
            "Provide --transaction-code or --transaction-id."
        )

    if transaction is None:
        raise StagingVerifyError("Controlled fixture transaction not found.")

    return transaction


def assert_controlled_fixture(db: Any, transaction: Any) -> Any:
    """Prove the target really is a controlled B11 staging fixture.

    The verifier must never inspect (or report on) an arbitrary staging
    transaction, so authenticity is established before any exit-gate
    invariant is evaluated. Anything that is not provably a controlled
    fixture is refused.
    """
    failures: list[str] = []

    code = (transaction.transaction_code or "").strip()

    if not code.startswith(CONTROLLED_FIXTURE_PREFIX):
        failures.append("controlled_fixture_prefix")

    actions = _reject_actions(db, int(transaction.id))

    if len(actions) != 1:
        failures.append("single_reject_action")

    action = actions[0] if len(actions) == 1 else None

    if action is not None:
        payload = dict(action.payload or {})

        if not str(payload.get(CONTROLLED_FIXTURE_MARKER) or "").strip():
            failures.append("controlled_fixture_marker")
        if payload.get("environment") != "staging":
            failures.append("environment_staging")
        if payload.get("decision") != CONTROLLED_REJECT_DECISION:
            failures.append("decision_reject")
        if int(payload.get("transaction_id") or 0) != int(transaction.id):
            failures.append("payload_transaction_id")
        if (payload.get("transaction_code") or "").strip() != code:
            failures.append("payload_transaction_code")
        if int(action.user_id) != int(transaction.user_id or 0):
            failures.append("action_user_match")

        item_package_ids = {
            int(value)
            for value in db.scalars(
                select(TransactionItem.package_id).where(
                    TransactionItem.transaction_code == code
                )
            ).all()
        }
        payload_package_ids = {
            int(value) for value in payload.get("package_ids") or []
        }
        if not item_package_ids or payload_package_ids != item_package_ids:
            failures.append("package_identity_match")

    if failures:
        raise StagingVerifyError(
            "Target is not a controlled B11 staging reject fixture; "
            "refused:\n- " + "\n- ".join(failures)
        )

    return action


def verify_staging_reject(
    db: Any,
    *,
    transaction_id: int | None = None,
    transaction_code: str | None = None,
) -> dict[str, Any]:
    """Evaluate the exit-gate invariants. Read-only."""
    transaction = _load_transaction(
        db,
        transaction_id=transaction_id,
        transaction_code=transaction_code,
    )

    # Authenticity first: never report exit-gate state for a foreign row.
    assert_controlled_fixture(db, transaction)

    actions = _reject_actions(db, int(transaction.id))
    completed = [action for action in actions if action.status == "completed"]
    action = completed[0] if len(completed) == 1 else None

    audit_count = _finalize_audit_count(db, int(transaction.id))
    entitlement_count = _entitlement_count(db, transaction)

    payload = dict((action.payload or {}) if action is not None else {})
    reclaimable = bool(
        payload.get("delivery_started_at")
        and not payload.get("delivery_checkpoint")
    )

    failed: list[str] = []

    if transaction.status != "rejected":
        failed.append("transaction_rejected")

    if action is None:
        failed.append("reject_action_completed")

    if audit_count != 1:
        failed.append("reject_finalize_audit_exactly_once")

    if entitlement_count != 0:
        failed.append("entitlement_absent")

    if reclaimable:
        failed.append("reject_action_not_reclaimable")

    result: dict[str, Any] = {
        "ok": not failed,
        "failed": failed,
        "target": "controlled_fixture",
        "transaction_id": int(transaction.id),
        "transaction_code": transaction.transaction_code,
        "transaction_status": transaction.status,
        "reject_action_count": len(actions),
        "reject_action_completed_count": len(completed),
        "action_id": int(action.id) if action is not None else None,
        "action_status": action.status if action is not None else None,
        "attempt_count": int(action.attempt_count) if action is not None else None,
        "completed_at_present": bool(
            action is not None
            and (
                action.processed_at is not None
                or (action.result or {}).get("completed_at")
            )
        ),
        "last_error_present": bool(
            action is not None and (action.last_error or "").strip()
        ),
        "audit_count": audit_count,
        "entitlement_count": entitlement_count,
    }
    return result


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Verify the B11 staging controlled reject exit gate. "
            "Read-only; no Telegram request."
        )
    )
    parser.add_argument("--transaction-code", default=None)
    parser.add_argument("--transaction-id", type=int, default=None)
    return parser.parse_args()


def _render_url(engine_url: Any) -> str:
    render = getattr(engine_url, "render_as_string", None)
    if callable(render):
        return str(render(hide_password=False))
    return str(engine_url)


def main() -> None:
    from app.db.session import SessionLocal, engine

    args = parse_args()

    # Read-only still means "never read production": prove the staging
    # identity before a single row is queried.
    expected = configured_staging_identity(app_settings)

    try:
        assert_staging_identity(
            app_env=getattr(app_settings, "app_env", None),
            database_url=_render_url(engine.url),
            expected_database=expected.database,
            expected_host=expected.host,
            expected_port=expected.port,
            expected_user=expected.user,
            production_database=getattr(
                app_settings, "payment_import_production_database", ""
            ),
        )
    except StagingIdentityError as exc:
        print("=== B11 STAGING REJECT EXIT GATE ===")
        print(f"RESULT: FAIL\nREASON: {exc}")
        raise SystemExit(2) from exc

    # The URL states intent; the server states the truth.
    try:
        with engine.connect() as connection:
            assert_connected_staging_identity(
                connection,
                expected_database=expected.database,
                expected_user=expected.user,
            )
    except StagingIdentityError as exc:
        print("=== B11 STAGING REJECT EXIT GATE ===")
        print(f"RESULT: FAIL\nREASON: {exc}")
        raise SystemExit(2) from exc

    try:
        with SessionLocal() as db:
            result = verify_staging_reject(
                db,
                transaction_id=args.transaction_id,
                transaction_code=args.transaction_code,
            )
    except StagingVerifyError as exc:
        print("=== B11 STAGING REJECT EXIT GATE ===")
        print(f"RESULT: FAIL\nREASON: {exc}")
        raise SystemExit(2) from exc

    print("=== B11 STAGING REJECT EXIT GATE ===")
    print(f"TRANSACTION_ID        : {result['transaction_id']}")
    print(f"TRANSACTION_CODE      : {result['transaction_code']}")
    print(f"TRANSACTION_STATUS    : {result['transaction_status']}")
    print(f"REJECT_ACTION_ID      : {result['action_id']}")
    print(f"REJECT_ACTION_STATUS  : {result['action_status']}")
    print(f"ATTEMPT_COUNT         : {result['attempt_count']}")
    print(f"COMPLETED_AT_PRESENT  : {result['completed_at_present']}")
    print(f"LAST_ERROR_PRESENT    : {result['last_error_present']}")
    print(f"FINALIZE_AUDIT_COUNT  : {result['audit_count']}")
    print(f"ENTITLEMENT_COUNT     : {result['entitlement_count']}")
    print("TELEGRAM_API          : NOT CALLED")

    if result["ok"]:
        print("RESULT: PASS")
    else:
        print("RESULT: FAIL")
        for name in result["failed"]:
            print(f"INVARIANT_FAILED: {name}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
