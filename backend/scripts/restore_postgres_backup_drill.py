"""Controlled restore drill against a dedicated disposable PostgreSQL (OPS-006).

Safety contract:
- refuses APP_ENV=production unconditionally;
- refuses any target that does not match RESTORE_DRILL_DB_* identity exactly
  (loopback host, explicit port, exact database/user);
- refuses production-looking database names;
- resets ONLY the approved disposable target schema;
- NEVER connects to production; the target URL comes from env/config and the
  script never prints it.

Usage:
    python scripts/restore_postgres_backup_drill.py <backup-key> --execute-drill
    python scripts/restore_postgres_backup_drill.py <backup-key> --dry-run
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> int:
    parser = argparse.ArgumentParser(description="Run one controlled restore drill.")
    parser.add_argument("backup_key", help="Managed backup key (backup-YYYYMMDD-HHMMSS).")
    parser.add_argument(
        "--execute-drill",
        action="store_true",
        help="Actually reset + restore the approved disposable target.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate identity + guards without touching the target.",
    )
    args = parser.parse_args()

    from app.core.config import settings
    from app.services.backup_service import (
        MANAGED_KEY_RE,
        parse_database_identity,
        restore_target_url,
        validate_restore_separation,
        validate_restore_target,
    )

    if not MANAGED_KEY_RE.fullmatch(args.backup_key):
        print("DRILL: INVALID backup key format.")
        return 2

    try:
        target_url = restore_target_url()
        target = parse_database_identity(target_url)
        source = parse_database_identity(settings.database_url)
    except ValueError as exc:
        print(f"GUARD   : REFUSED — {exc}")
        return 2
    errors = validate_restore_target(
        target_identity=target,
        expected_host=settings.restore_drill_db_host,
        expected_port=settings.restore_drill_db_port,
        expected_database=settings.restore_drill_db_name,
        expected_user=settings.restore_drill_db_user,
        allowed_hosts=settings.restore_drill_allowed_hosts,
        forbidden_db_names=settings.restore_forbidden_db_names,
        app_env=settings.app_env,
    )
    print(f"TARGET  : {target.safe_label()} (user={target.user})")
    print(f"APP_ENV : {settings.app_env}")
    if errors:
        for err in errors:
            print(f"GUARD   : REFUSED — {err}")
        return 2
    try:
        validate_restore_separation(source, target)
    except ValueError as exc:
        print(f"GUARD   : REFUSED — {exc}")
        return 2
    print("GUARD   : target identity validated (disposable contract satisfied)")

    if args.dry_run or not args.execute_drill:
        print("DRY-RUN: no reset, no restore. Pass --execute-drill to run.")
        return 0

    from app.db.session import SessionLocal
    from app.services.backup_service import run_restore_drill

    # SessionLocal stays pointed at the record store (DATABASE_URL); the
    # drill target is the dedicated disposable URL so backup_records is
    # never the database being dropped/restored.
    session = SessionLocal()
    try:
        try:
            result = run_restore_drill(
                session, backup_key=args.backup_key, target_database_url=target_url
            )
        except ValueError as exc:
            print(f"DRILL   : FAIL ({exc})")
            return 1
        for name, passed in result.invariants.items():
            print(f"INVARIANT {name}: {'PASS' if passed else 'FAIL'}")
        if result.alembic_revision:
            print(f"REVISION: {result.alembic_revision}")
        if result.ok:
            print("DRILL   : PASS (restore_tested_at recorded)")
            return 0
        for failure in result.failures:
            print(f"FAILURE : {failure}")
        return 1
    finally:
        session.close()


if __name__ == "__main__":
    raise SystemExit(main())
