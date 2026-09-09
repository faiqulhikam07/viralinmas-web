import argparse
import sqlite3
from pathlib import Path

from sqlalchemy import delete, func, insert, select, text
from sqlalchemy.orm import Session

from app.db.session import engine
from app.models import (
    BroadcastMediaType,
    BroadcastTemplate,
)
from scripts.import_payment_sqlite import (
    sha256,
    verify_target_database,
)


def clean_text(value):
    if value is None:
        return None

    value = str(value).strip()
    return value or None


def normalize_media_type(value):
    raw = clean_text(value)

    # Legacy NULL berarti broadcast text.
    if raw is None or raw == "text":
        return BroadcastMediaType.TEXT

    if raw == "photo":
        return BroadcastMediaType.PHOTO

    if raw == "video":
        return BroadcastMediaType.VIDEO

    raise ValueError(
        f"media_type tidak dikenal: {raw!r}"
    )


def map_template(row):
    media_type = normalize_media_type(
        row["media_type"]
    )

    name = clean_text(row["name"])
    caption = clean_text(row["caption"])
    file_id = clean_text(row["file_id"])
    button_text = clean_text(row["button_text"])
    button_url = clean_text(row["button_url"])

    if not name:
        raise ValueError(
            "template tanpa name."
        )

    if not caption:
        raise ValueError(
            "template tanpa caption."
        )

    if (
        media_type
        in {
            BroadcastMediaType.PHOTO,
            BroadcastMediaType.VIDEO,
        }
        and not file_id
    ):
        raise ValueError(
            "template media tanpa file_id."
        )

    if bool(button_text) != bool(button_url):
        raise ValueError(
            "button_text/button_url tidak lengkap."
        )

    return {
        # Pertahankan ID legacy 1:1.
        "id": int(row["id"]),
        "name": name,
        "media_type": media_type,
        "file_id": file_id,
        "caption": caption,
        "button_text": button_text,
        "button_url": button_url,
        "legacy_created_by": row["created_by"],
    }


def target_count(db):
    return int(
        db.scalar(
            select(func.count())
            .select_from(BroadcastTemplate)
        )
        or 0
    )


def sync_id_sequence(db):
    db.execute(text("""
        SELECT setval(
            pg_get_serial_sequence(
                'broadcast_templates',
                'id'
            ),
            COALESCE(
                (
                    SELECT MAX(id)
                    FROM broadcast_templates
                ),
                1
            ),
            true
        )
    """))


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Import Payment non-core Batch 4 "
            "broadcast templates SQLite -> PostgreSQL DEV."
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

        source_rows = sqlite_db.execute("""
            SELECT
                id,
                name,
                media_type,
                file_id,
                caption,
                button_text,
                button_url,
                created_by
            FROM broadcast_templates
            ORDER BY id
        """).fetchall()

        try:
            rows = [
                map_template(row)
                for row in source_rows
            ]
        except ValueError as exc:
            raise SystemExit(
                f"STOP: {exc}"
            ) from exc

        source_ids = [
            row["id"]
            for row in rows
        ]

        if len(source_ids) != len(set(source_ids)):
            raise SystemExit(
                "STOP: duplicate template ID."
            )

        text_count = sum(
            row["media_type"]
            == BroadcastMediaType.TEXT
            for row in rows
        )

        photo_count = sum(
            row["media_type"]
            == BroadcastMediaType.PHOTO
            for row in rows
        )

        video_count = sum(
            row["media_type"]
            == BroadcastMediaType.VIDEO
            for row in rows
        )

        with_button = sum(
            bool(row["button_text"])
            for row in rows
        )

        print("=" * 72)
        print("PAYMENT NON-CORE BATCH 4")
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
            f"broadcast_templates     : "
            f"{len(rows)}"
        )
        print(
            f"TEXT                    : "
            f"{text_count}"
        )
        print(
            f"PHOTO                   : "
            f"{photo_count}"
        )
        print(
            f"VIDEO                   : "
            f"{video_count}"
        )
        print(
            f"with button             : "
            f"{with_button}"
        )
        print(
            f"without button          : "
            f"{len(rows) - with_button}"
        )

        print()
        print("MAPPING")
        print("-" * 72)
        print(
            "legacy media_type NULL  -> TEXT"
        )
        print(
            "legacy created_by       -> legacy_created_by"
        )
        print(
            "legacy template ID      -> preserved 1:1"
        )

        with Session(engine) as db:
            existing = target_count(db)

            print()
            print("TARGET BEFORE")
            print("-" * 72)
            print(
                f"broadcast_templates     : "
                f"{existing}"
            )

            if args.dry_run:
                print()
                print("VALIDATION")
                print("-" * 72)
                print(
                    "name/caption            : OK"
                )
                print(
                    "media/file_id           : OK"
                )
                print(
                    "button pair             : OK"
                )
                print(
                    "legacy IDs              : OK"
                )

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
                    "STOP: broadcast_templates "
                    "sudah berisi data."
                )

            if db.in_transaction():
                db.rollback()

            try:
                if args.replace:
                    db.execute(
                        delete(BroadcastTemplate)
                    )

                if rows:
                    db.execute(
                        insert(
                            BroadcastTemplate.__table__
                        ),
                        rows,
                    )

                    sync_id_sequence(db)

                actual = target_count(db)

                actual_ids = set(
                    db.scalars(
                        select(
                            BroadcastTemplate.id
                        )
                    ).all()
                )

                print()
                print("IMPORT")
                print("-" * 72)
                print(
                    f"broadcast_templates     : "
                    f"{len(rows)} inserted"
                )
                print(
                    "ID sequence              : synced"
                )

                print()
                print("VERIFY")
                print("-" * 72)
                print(
                    f"count expected={len(rows)} "
                    f"target={actual}"
                )
                print(
                    "legacy IDs preserved     : "
                    f"{'OK' if actual_ids == set(source_ids) else 'MISMATCH'}"
                )

                if actual != len(rows):
                    raise RuntimeError(
                        "template count mismatch."
                    )

                if actual_ids != set(source_ids):
                    raise RuntimeError(
                        "template ID mismatch."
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
        print("BATCH 4 IMPORT SELESAI.")
        print("=" * 72)

    finally:
        sqlite_db.close()


if __name__ == "__main__":
    main()
