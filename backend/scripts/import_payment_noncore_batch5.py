import argparse
import json
import sqlite3
from pathlib import Path
from zoneinfo import ZoneInfo

from sqlalchemy import delete, insert, select, text
from sqlalchemy.orm import Session

from app.db.session import engine
from app.models import PaymentSupportTicket
from scripts.import_payment_sqlite import (
    parse_datetime,
    sha256,
    verify_target_database,
)


VALID_STATUSES = {
    "open",
    "replied",
    "closed",
}


def clean_text(value):
    if value is None:
        return None

    value = str(value).strip()
    return value or None


def parse_owner_refs(value):
    raw = value if value is not None else "[]"

    try:
        parsed = json.loads(raw)
    except Exception as exc:
        raise ValueError(
            "owner_messages_json bukan JSON valid."
        ) from exc

    if not isinstance(parsed, list):
        raise ValueError(
            "owner_messages_json harus list."
        )

    for item in parsed:
        if not isinstance(item, dict):
            raise ValueError(
                "owner message ref harus object."
            )

        if set(item.keys()) != {
            "chat_id",
            "message_id",
        }:
            raise ValueError(
                "owner message ref punya format tidak dikenal."
            )

    return parsed


def map_ticket(row, timezone):
    status = clean_text(row["status"]) or "open"

    if status not in VALID_STATUSES:
        raise ValueError(
            f"status support tidak dikenal: {status!r}"
        )

    first_name = clean_text(row["first_name"])
    topic = clean_text(row["topic"])
    message = clean_text(row["message"])

    if row["user_id"] is None:
        raise ValueError("support ticket tanpa user_id.")

    if not first_name:
        raise ValueError("support ticket tanpa first_name.")

    if not topic:
        raise ValueError("support ticket tanpa topic.")

    if not message:
        raise ValueError("support ticket tanpa message.")

    created_at = parse_datetime(
        row["created_at"],
        timezone,
    )

    if created_at is None:
        raise ValueError(
            "support ticket tanpa created_at."
        )

    replied_at = parse_datetime(
        row["replied_at"],
        timezone,
    )

    if status in {"replied", "closed"} and replied_at is None:
        raise ValueError(
            "replied/closed ticket tanpa replied_at."
        )

    if status == "open" and replied_at is not None:
        raise ValueError(
            "open ticket punya replied_at."
        )

    return {
        "id": int(row["id"]),
        "user_id": int(row["user_id"]),
        "first_name": first_name,
        "username": clean_text(row["username"]),
        "topic": topic,
        "message": message,
        "status": status,
        "created_at": created_at,
        "replied_at": replied_at,
        "legacy_owner_message_refs": parse_owner_refs(
            row["owner_messages_json"]
        ),
    }


def signature(row):
    owner_refs = json.dumps(
        row["legacy_owner_message_refs"],
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )

    return (
        row["id"],
        row["user_id"],
        row["first_name"],
        row["username"],
        row["topic"],
        row["message"],
        row["status"],
        row["created_at"],
        row["replied_at"],
        owner_refs,
    )


def sync_sequence(db):
    db.execute(text("""
        SELECT setval(
            pg_get_serial_sequence(
                'payment_support_tickets',
                'id'
            ),
            COALESCE(
                (
                    SELECT MAX(id)
                    FROM payment_support_tickets
                ),
                1
            ),
            true
        )
    """))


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

    source = Path(args.source).resolve()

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

        source_rows = sqlite_db.execute("""
            SELECT
                id,
                user_id,
                first_name,
                username,
                topic,
                message,
                status,
                created_at,
                replied_at,
                owner_messages_json
            FROM contact_messages
            ORDER BY id
        """).fetchall()

        try:
            rows = [
                map_ticket(row, timezone)
                for row in source_rows
            ]
        except ValueError as exc:
            raise SystemExit(
                f"STOP: {exc}"
            ) from exc

        ids = [
            row["id"]
            for row in rows
        ]

        if len(ids) != len(set(ids)):
            raise SystemExit(
                "STOP: duplicate legacy support ID."
            )

        status_counts = {
            status: sum(
                row["status"] == status
                for row in rows
            )
            for status in sorted(VALID_STATUSES)
        }

        owner_ref_rows = sum(
            bool(row["legacy_owner_message_refs"])
            for row in rows
        )

        owner_refs = sum(
            len(row["legacy_owner_message_refs"])
            for row in rows
        )

        print("=" * 72)
        print("PAYMENT NON-CORE BATCH 5")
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
        print("SOURCE")
        print("-" * 72)
        print(
            f"support tickets         : {len(rows)}"
        )
        print(
            f"open                    : {status_counts['open']}"
        )
        print(
            f"replied                 : {status_counts['replied']}"
        )
        print(
            f"closed                  : {status_counts['closed']}"
        )
        print(
            f"rows with legacy refs   : {owner_ref_rows}"
        )
        print(
            f"legacy refs total       : {owner_refs}"
        )

        expected_signatures = {
            signature(row)
            for row in rows
        }

        source_user_ids = {
            row["user_id"]
            for row in rows
        }

        with Session(engine) as db:
            existing = len(
                db.scalars(
                    select(PaymentSupportTicket.id)
                ).all()
            )

            print()
            print("TARGET BEFORE")
            print("-" * 72)
            print(
                f"payment_support_tickets : {existing}"
            )

            target_users = set(
                db.execute(
                    text("SELECT user_id FROM users")
                ).scalars().all()
            )

            missing_target_users = (
                source_user_ids
                - target_users
            )

            if missing_target_users:
                raise SystemExit(
                    "STOP: ada support user yang belum "
                    "tersedia di PostgreSQL users."
                )

            if args.dry_run:
                print()
                print("VALIDATION")
                print("-" * 72)
                print("status/time             : OK")
                print("owner refs JSON         : OK")
                print("target users            : OK")
                print("legacy IDs              : OK")
                print()
                print("DRY RUN selesai.")
                print(
                    "Tidak ada data PostgreSQL "
                    "yang diubah."
                )
                return

            if existing and not args.replace:
                raise SystemExit(
                    "STOP: payment_support_tickets "
                    "sudah berisi data."
                )

            if db.in_transaction():
                db.rollback()

            try:
                if args.replace:
                    db.execute(
                        delete(PaymentSupportTicket)
                    )

                if rows:
                    db.execute(
                        insert(
                            PaymentSupportTicket.__table__
                        ),
                        rows,
                    )

                    sync_sequence(db)

                actual_rows = db.execute(
                    select(
                        PaymentSupportTicket.id,
                        PaymentSupportTicket.user_id,
                        PaymentSupportTicket.first_name,
                        PaymentSupportTicket.username,
                        PaymentSupportTicket.topic,
                        PaymentSupportTicket.message,
                        PaymentSupportTicket.status,
                        PaymentSupportTicket.created_at,
                        PaymentSupportTicket.replied_at,
                        PaymentSupportTicket.legacy_owner_message_refs,
                    )
                ).mappings().all()

                actual_signatures = {
                    signature(row)
                    for row in actual_rows
                }

                actual_status = {
                    status: sum(
                        row["status"] == status
                        for row in actual_rows
                    )
                    for status in sorted(VALID_STATUSES)
                }

                actual_owner_ref_rows = sum(
                    bool(
                        row[
                            "legacy_owner_message_refs"
                        ]
                    )
                    for row in actual_rows
                )

                actual_owner_refs = sum(
                    len(
                        row[
                            "legacy_owner_message_refs"
                        ]
                    )
                    for row in actual_rows
                )

                print()
                print("VERIFY / RECONCILIATION")
                print("-" * 72)
                print(
                    f"rows expected={len(rows)} "
                    f"target={len(actual_rows)}"
                )
                print(
                    "legacy IDs preserved     : "
                    f"{'OK' if {r['id'] for r in rows} == {r['id'] for r in actual_rows} else 'MISMATCH'}"
                )
                print(
                    "status counts            : "
                    f"{'OK' if status_counts == actual_status else 'MISMATCH'}"
                )
                print(
                    "legacy refs              : "
                    f"{'OK' if owner_ref_rows == actual_owner_ref_rows and owner_refs == actual_owner_refs else 'MISMATCH'}"
                )
                print(
                    "exact source mapping     : "
                    f"{'OK' if expected_signatures == actual_signatures else 'MISMATCH'}"
                )

                if len(actual_rows) != len(rows):
                    raise RuntimeError(
                        "support row count mismatch."
                    )

                if status_counts != actual_status:
                    raise RuntimeError(
                        "support status mismatch."
                    )

                if (
                    owner_ref_rows
                    != actual_owner_ref_rows
                    or owner_refs
                    != actual_owner_refs
                ):
                    raise RuntimeError(
                        "legacy owner refs mismatch."
                    )

                if (
                    expected_signatures
                    != actual_signatures
                ):
                    raise RuntimeError(
                        "exact support mapping mismatch."
                    )

                db.commit()

            except Exception:
                db.rollback()
                print(
                    "IMPORT GAGAL. Transaction rollback."
                )
                raise

        print()
        print("=" * 72)
        print("BATCH 5 RECONCILIATION OK")
        print("=" * 72)

    finally:
        sqlite_db.close()


if __name__ == "__main__":
    main()
