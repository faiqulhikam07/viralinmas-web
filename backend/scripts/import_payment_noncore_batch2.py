import argparse
import sqlite3
from pathlib import Path

from sqlalchemy import delete, func, insert, select
from sqlalchemy.orm import Session

from app.db.session import engine
from app.models import PaymentSettings
from scripts.import_payment_sqlite import (
    sha256,
    verify_target_database,
)


REQUIRED_OPERATIONAL_KEYS = {
    "banner_file_id",
    "dana_number",
    "maintenance_mode",
    "qris_file_id",
}

OPTIONAL_OPERATIONAL_KEYS = {
    "main_caption",
}

OPERATIONAL_KEYS = (
    REQUIRED_OPERATIONAL_KEYS
    | OPTIONAL_OPERATIONAL_KEYS
)

RETIRED_KEYS = {
    "payment_info_json_migrated",
    "pending_approvals_json_migrated",
    "vs_configs_json_migrated",
}


def parse_legacy_bool(value: str) -> bool:
    raw = str(value).strip().lower()

    true_values = {
        "1",
        "true",
        "yes",
        "on",
    }

    false_values = {
        "0",
        "false",
        "no",
        "off",
    }

    if raw in true_values:
        return True

    if raw in false_values:
        return False

    raise ValueError(
        "maintenance_mode tidak dapat "
        "dikonversi ke boolean."
    )


def target_count(db: Session) -> int:
    return int(
        db.scalar(
            select(func.count())
            .select_from(PaymentSettings)
        )
        or 0
    )


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Import Payment non-core Batch 2 "
            "settings SQLite -> PostgreSQL DEV."
        )
    )

    parser.add_argument("source")

    parser.add_argument(
        "--dry-run",
        action="store_true",
    )

    parser.add_argument(
        "--replace",
        action="store_true",
    )

    args = parser.parse_args()

    source = Path(
        args.source
    ).expanduser().resolve()

    if not source.is_file():
        raise SystemExit(
            f"STOP: source tidak ditemukan: {source}"
        )

    verify_target_database(
        replace=args.replace,
        dry_run=args.dry_run,
    )

    sqlite_db = sqlite3.connect(
        f"file:{source.as_posix()}?mode=ro",
        uri=True,
    )

    sqlite_db.row_factory = sqlite3.Row

    try:
        integrity = sqlite_db.execute(
            "PRAGMA integrity_check"
        ).fetchone()[0]

        if integrity != "ok":
            raise SystemExit(
                "STOP: SQLite integrity_check gagal: "
                f"{integrity}"
            )

        rows = sqlite_db.execute("""
            SELECT key, value
            FROM settings
            ORDER BY key
        """).fetchall()

        source_settings = {
            row["key"]: row["value"]
            for row in rows
        }

        source_keys = set(
            source_settings.keys()
        )

        missing = (
            REQUIRED_OPERATIONAL_KEYS
            - source_keys
        )

        unknown = (
            source_keys
            - OPERATIONAL_KEYS
            - RETIRED_KEYS
        )

        retired_found = (
            source_keys
            & RETIRED_KEYS
        )

        if missing:
            raise SystemExit(
                "STOP: operational settings "
                "tidak lengkap: "
                + ", ".join(sorted(missing))
            )

        if unknown:
            raise SystemExit(
                "STOP: ditemukan settings "
                "yang belum diklasifikasikan: "
                + ", ".join(sorted(unknown))
            )

        try:
            maintenance_mode = parse_legacy_bool(
                source_settings[
                    "maintenance_mode"
                ]
            )
        except ValueError as exc:
            raise SystemExit(
                f"STOP: {exc}"
            ) from exc

        payment_settings = {
            "id": 1,
            "maintenance_mode": (
                maintenance_mode
            ),
            "dana_number": (
                source_settings[
                    "dana_number"
                ]
            ),
            "qris_file_id": (
                source_settings[
                    "qris_file_id"
                ]
            ),
            "banner_file_id": (
                source_settings[
                    "banner_file_id"
                ]
            ),
            "main_caption": (
                source_settings.get(
                    "main_caption"
                )
            ),
        }

        print("=" * 72)
        print("PAYMENT NON-CORE BATCH 2")
        print("=" * 72)

        print(f"Source          : {source}")
        print(f"SHA256          : {sha256(source)}")
        print(
            f"Target database : "
            f"{engine.url.database}"
        )
        print(
            f"Mode            : "
            f"{'DRY RUN' if args.dry_run else 'IMPORT'}"
        )
        print(f"Replace         : {args.replace}")

        print()
        print("SOURCE")
        print("-" * 72)
        print(
            f"settings total          : "
            f"{len(rows)}"
        )
        print(
            f"operational recognized  : "
            f"{len(OPERATIONAL_KEYS)}"
        )
        print(
            f"retired recognized      : "
            f"{len(retired_found)}"
        )
        print(
            f"unknown                 : "
            f"{len(unknown)}"
        )

        print()
        print("VALIDATION")
        print("-" * 72)
        print(
            "maintenance_mode bool    : OK"
        )
        print(
            "operational keys complete: OK"
        )
        print(
            "legacy markers retired   : "
            f"{len(retired_found)}"
        )

        with Session(engine) as db:
            existing = target_count(db)

            print()
            print("TARGET BEFORE")
            print("-" * 72)
            print(
                f"payment_settings         : "
                f"{existing} rows"
            )

            if args.dry_run:
                print()
                print("DRY RUN selesai.")
                print(
                    "Tidak ada data PostgreSQL "
                    "yang diubah."
                )
                return

            if (
                existing
                and not args.replace
            ):
                raise SystemExit(
                    "STOP: payment_settings "
                    "sudah berisi data."
                )

            if db.in_transaction():
                db.rollback()

            try:
                if args.replace:
                    db.execute(
                        delete(PaymentSettings)
                    )

                db.execute(
                    insert(
                        PaymentSettings.__table__
                    ),
                    [payment_settings],
                )

                actual = target_count(db)

                print()
                print("IMPORT")
                print("-" * 72)
                print(
                    "payment_settings         : "
                    "1 inserted"
                )
                print(
                    "retired markers          : "
                    f"{len(retired_found)} skipped"
                )

                print()
                print("VERIFY")
                print("-" * 72)
                print(
                    f"expected=1 target={actual}"
                )

                if actual != 1:
                    raise RuntimeError(
                        "payment_settings "
                        "count mismatch."
                    )

                db.commit()

            except Exception:
                db.rollback()

                print()
                print(
                    "IMPORT GAGAL. "
                    "Transaction rollback."
                )

                raise

        print()
        print("=" * 72)
        print("BATCH 2 IMPORT SELESAI.")
        print("=" * 72)

    finally:
        sqlite_db.close()


if __name__ == "__main__":
    main()
