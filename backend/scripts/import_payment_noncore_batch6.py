import argparse
import json
import sqlite3
from pathlib import Path
from zoneinfo import ZoneInfo

from sqlalchemy import delete, insert, select, text
from sqlalchemy.orm import Session

from app.db.session import engine
from app.models import PaymentVsConfig
from scripts.import_payment_sqlite import (
    parse_datetime,
    sha256,
    verify_target_database,
)


EXPECTED_EMPTY = {
    "legacy_sync_requests",
    "pending_approvals",
    "vs_pending_approvals",
    "vs_approved_cache",
}


def parse_prices(value):
    raw = value if value is not None else "[]"

    try:
        parsed = json.loads(raw)
    except Exception as exc:
        raise ValueError(
            "prices_json bukan JSON valid."
        ) from exc

    if not isinstance(parsed, list):
        raise ValueError(
            "prices_json harus berupa list."
        )

    return parsed


def map_config(row, timezone):
    if row["admin_id"] is None:
        raise ValueError(
            "vs_configs tanpa admin_id."
        )

    return {
        "legacy_admin_id": int(
            row["admin_id"]
        ),
        "caption": row["caption"] or "",
        "image_file_id": row["image"] or "",
        "prices": parse_prices(
            row["prices_json"]
        ),
        "legacy_updated_at": parse_datetime(
            row["updated_at"],
            timezone,
        ),
    }


def signature(row):
    prices = json.dumps(
        row["prices"],
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )

    return (
        row["legacy_admin_id"],
        row["caption"],
        row["image_file_id"],
        prices,
        row["legacy_updated_at"],
    )


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("source")

    parser.add_argument(
        "--naive-timezone",
        required=True,
    )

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
    ).resolve()

    if not source.is_file():
        raise SystemExit(
            f"STOP: source tidak ditemukan: {source}"
        )

    timezone = ZoneInfo(
        args.naive_timezone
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
                f"STOP: SQLite integrity gagal: {integrity}"
            )

        skipped_counts = {}

        for table in sorted(EXPECTED_EMPTY):
            count = sqlite_db.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]

            skipped_counts[table] = count

            if count != 0:
                raise SystemExit(
                    f"STOP: {table} ternyata "
                    f"punya {count} row. "
                    "Jangan retire otomatis."
                )

        admin_rows = [
            {
                "id": int(row["id"]),
                "nama": (
                    str(
                        row["nama"]
                        or ""
                    ).strip()
                    or f"Admin {row['id']}"
                ),
                "vs_enabled": bool(
                    row["vs_enabled"]
                ),
            }
            for row
            in sqlite_db.execute(
                """
                SELECT
                    id,
                    nama,
                    vs_enabled
                FROM admins
                ORDER BY id
                """
            ).fetchall()
        ]

        admin_ids = [
            row["id"]
            for row in admin_rows
        ]

        if (
            len(admin_ids)
            != len(set(admin_ids))
        ):
            raise SystemExit(
                "STOP: duplicate legacy admin ID."
            )

        source_rows = sqlite_db.execute("""
            SELECT
                admin_id,
                caption,
                image,
                prices_json,
                updated_at
            FROM vs_configs
            ORDER BY admin_id
        """).fetchall()

        try:
            rows = [
                map_config(row, timezone)
                for row in source_rows
            ]
        except ValueError as exc:
            raise SystemExit(
                f"STOP: {exc}"
            ) from exc

        ids = [
            row["legacy_admin_id"]
            for row in rows
        ]

        if len(ids) != len(set(ids)):
            raise SystemExit(
                "STOP: duplicate legacy admin_id."
            )

        total_prices = sum(
            len(row["prices"])
            for row in rows
        )

        configs_with_caption = sum(
            bool(row["caption"])
            for row in rows
        )

        configs_with_image = sum(
            bool(row["image_file_id"])
            for row in rows
        )

        print("=" * 72)
        print("PAYMENT NON-CORE BATCH 6 FINAL")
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

        print()
        print("MIGRATE")
        print("-" * 72)
        print(
            f"vs_configs              : "
            f"{len(rows)}"
        )
        print(
            f"configs with caption    : "
            f"{configs_with_caption}"
        )
        print(
            f"configs with image      : "
            f"{configs_with_image}"
        )
        print(
            f"price entries total     : "
            f"{total_prices}"
        )

        print()
        print("RETIRE / NO DATA")
        print("-" * 72)

        for table, count in skipped_counts.items():
            print(
                f"{table:<26}: {count}"
            )

        print(
            f"{'payment bot admins':<26}: "
            f"{len(admin_rows)}"
        )

        expected_signatures = {
            signature(row)
            for row in rows
        }

        with Session(engine) as db:
            existing = db.scalars(
                select(
                    PaymentVsConfig.legacy_admin_id
                )
            ).all()

            admin_existing = db.execute(
                text(
                    """
                    SELECT id
                    FROM payment_bot_admins
                    """
                )
            ).scalars().all()

            print()
            print("TARGET BEFORE")
            print("-" * 72)
            print(
                f"payment_vs_configs      : "
                f"{len(existing)}"
            )
            print(
                f"payment_bot_admins      : "
                f"{len(admin_existing)}"
            )

            if args.dry_run:
                print()
                print("VALIDATION")
                print("-" * 72)
                print("prices JSON             : OK")
                print("legacy admin IDs        : OK")
                print("empty retired tables    : OK")

                print()
                print("DRY RUN selesai.")
                print(
                    "Tidak ada data PostgreSQL "
                    "yang diubah."
                )
                return

            if (
                (
                    existing
                    or admin_existing
                )
                and not args.replace
            ):
                raise SystemExit(
                    "STOP: target Batch 6 "
                    "sudah berisi data."
                )

            if db.in_transaction():
                db.rollback()

            try:
                if args.replace:
                    db.execute(
                        delete(PaymentVsConfig)
                    )

                    db.execute(
                        text(
                            """
                            DELETE FROM
                                payment_bot_admins
                            """
                        )
                    )

                if rows:
                    db.execute(
                        insert(
                            PaymentVsConfig.__table__
                        ),
                        rows,
                    )

                if admin_rows:
                    db.execute(
                        text(
                            """
                            INSERT INTO
                                payment_bot_admins (
                                    id,
                                    nama,
                                    vs_enabled
                                )
                            VALUES (
                                :id,
                                :nama,
                                :vs_enabled
                            )
                            """
                        ),
                        admin_rows,
                    )

                actual_admin_rows = db.execute(
                    text(
                        """
                        SELECT
                            id,
                            nama,
                            vs_enabled
                        FROM payment_bot_admins
                        ORDER BY id
                        """
                    )
                ).mappings().all()

                actual_rows = db.execute(
                    select(
                        PaymentVsConfig.legacy_admin_id,
                        PaymentVsConfig.caption,
                        PaymentVsConfig.image_file_id,
                        PaymentVsConfig.prices,
                        PaymentVsConfig.legacy_updated_at,
                    )
                ).mappings().all()

                actual_signatures = {
                    signature(row)
                    for row in actual_rows
                }

                print()
                print("VERIFY / RECONCILIATION")
                print("-" * 72)
                print(
                    f"rows expected={len(rows)} "
                    f"target={len(actual_rows)}"
                )

                print(
                    "legacy admin IDs         : "
                    f"{'OK' if {r['legacy_admin_id'] for r in rows} == {r['legacy_admin_id'] for r in actual_rows} else 'MISMATCH'}"
                )

                print(
                    "exact source mapping     : "
                    f"{'OK' if expected_signatures == actual_signatures else 'MISMATCH'}"
                )

                expected_admins = {
                    (
                        row["id"],
                        row["nama"],
                        bool(
                            row["vs_enabled"]
                        ),
                    )
                    for row in admin_rows
                }

                actual_admins = {
                    (
                        int(row["id"]),
                        row["nama"],
                        bool(
                            row["vs_enabled"]
                        ),
                    )
                    for row
                    in actual_admin_rows
                }

                print(
                    "payment bot admins       : "
                    f"{'OK' if expected_admins == actual_admins else 'MISMATCH'}"
                )

                if len(actual_rows) != len(rows):
                    raise RuntimeError(
                        "VS config count mismatch."
                    )

                if (
                    expected_admins
                    != actual_admins
                ):
                    raise RuntimeError(
                        "payment_bot_admins "
                        "mapping mismatch."
                    )

                if (
                    expected_signatures
                    != actual_signatures
                ):
                    raise RuntimeError(
                        "VS config exact mapping mismatch."
                    )

                db.commit()

            except Exception:
                db.rollback()

                print(
                    "IMPORT GAGAL. "
                    "Transaction rollback."
                )

                raise

        print()
        print("=" * 72)
        print("BATCH 6 RECONCILIATION OK")
        print("=" * 72)

    finally:
        sqlite_db.close()


if __name__ == "__main__":
    main()
