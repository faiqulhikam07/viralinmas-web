import argparse
import sqlite3
from pathlib import Path
from zoneinfo import ZoneInfo

from sqlalchemy import delete, func, insert, select
from sqlalchemy.orm import Session

from app.db.session import engine
from app.models import (
    PaymentChannel,
    PaymentChannelPurpose,
    PaymentChannelStatus,
    TelegramChannelAccessType,
)
from scripts.import_payment_sqlite import (
    parse_datetime,
    sha256,
    verify_target_database,
)


def clean_text(value):
    if value is None:
        return None

    value = str(value).strip()

    return value or None


def parse_access_type(value):
    raw = clean_text(value)

    if raw == "public":
        return TelegramChannelAccessType.PUBLIC

    if raw == "private":
        return TelegramChannelAccessType.PRIVATE

    raise ValueError(
        f"channel type tidak dikenal: {raw!r}"
    )


def parse_channel_status(value):
    raw = clean_text(value)

    if raw in (None, "unknown"):
        return PaymentChannelStatus.UNKNOWN

    if raw == "active":
        return PaymentChannelStatus.ACTIVE

    if raw == "inactive":
        return PaymentChannelStatus.INACTIVE

    raise ValueError(
        f"connected channel status tidak dikenal: {raw!r}"
    )


def map_testimonial_channel(row, naive_timezone):
    return {
        "name": clean_text(row["name"]),
        "purpose": PaymentChannelPurpose.TESTIMONIAL,
        "access_type": parse_access_type(
            row["type"]
        ),
        "chat_id": row["chat_id"],
        "username": clean_text(
            row["username"]
        ),
        "link": clean_text(
            row["link"]
        ),
        "status": PaymentChannelStatus.UNKNOWN,
        "last_checked_at": None,
        "created_at": parse_datetime(
            row["created_at"],
            naive_timezone,
        ),
        "updated_at": parse_datetime(
            row["updated_at"],
            naive_timezone,
        ),
    }


def map_connected_channel(row, naive_timezone):
    return {
        "name": clean_text(row["name"]),
        "purpose": PaymentChannelPurpose.CONNECTED,
        "access_type": parse_access_type(
            row["type"]
        ),
        "chat_id": row["chat_id"],
        "username": clean_text(
            row["username"]
        ),
        "link": clean_text(
            row["link"]
        ),
        "status": parse_channel_status(
            row["status"]
        ),
        "last_checked_at": parse_datetime(
            row["last_checked"],
            naive_timezone,
        ),
        "created_at": parse_datetime(
            row["created_at"],
            naive_timezone,
        ),
        "updated_at": parse_datetime(
            row["updated_at"],
            naive_timezone,
        ),
    }


def target_count(db):
    return int(
        db.scalar(
            select(func.count())
            .select_from(PaymentChannel)
        )
        or 0
    )


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Import Payment non-core Batch 3 "
            "channels SQLite -> PostgreSQL DEV."
        )
    )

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
    ).expanduser().resolve()

    if not source.is_file():
        raise SystemExit(
            f"STOP: source tidak ditemukan: {source}"
        )

    try:
        naive_timezone = ZoneInfo(
            args.naive_timezone
        )
    except Exception as exc:
        raise SystemExit(
            "STOP: timezone tidak valid."
        ) from exc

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

        testimonial_source = (
            sqlite_db.execute("""
                SELECT
                    id,
                    name,
                    chat_id,
                    username,
                    type,
                    link,
                    created_at,
                    updated_at
                FROM channels
                ORDER BY id
            """).fetchall()
        )

        connected_source = (
            sqlite_db.execute("""
                SELECT
                    id,
                    name,
                    type,
                    chat_id,
                    username,
                    link,
                    status,
                    last_checked,
                    created_at,
                    updated_at
                FROM connected_channels
                ORDER BY id
            """).fetchall()
        )

        try:
            testimonial_rows = [
                map_testimonial_channel(
                    row,
                    naive_timezone,
                )
                for row in testimonial_source
            ]

            connected_rows = [
                map_connected_channel(
                    row,
                    naive_timezone,
                )
                for row in connected_source
            ]

        except ValueError as exc:
            raise SystemExit(
                f"STOP: {exc}"
            ) from exc

        rows = (
            testimonial_rows
            + connected_rows
        )

        for row in rows:
            if not row["name"]:
                raise SystemExit(
                    "STOP: ditemukan channel "
                    "tanpa nama."
                )

            if (
                row["chat_id"] is None
                and not row["username"]
                and not row["link"]
            ):
                raise SystemExit(
                    "STOP: ditemukan channel "
                    "tanpa identifier Telegram."
                )

        print("=" * 72)
        print("PAYMENT NON-CORE BATCH 3")
        print("=" * 72)

        print(f"Source          : {source}")
        print(f"SHA256          : {sha256(source)}")
        print(
            f"Naive timezone  : "
            f"{args.naive_timezone}"
        )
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
            f"channels/testimonial    : "
            f"{len(testimonial_rows)}"
        )
        print(
            f"connected_channels      : "
            f"{len(connected_rows)}"
        )
        print(
            f"unified rows            : "
            f"{len(rows)}"
        )

        print()
        print("MAPPING")
        print("-" * 72)
        print(
            "channels                -> TESTIMONIAL"
        )
        print(
            "connected_channels      -> CONNECTED"
        )

        with Session(engine) as db:
            existing = target_count(db)

            print()
            print("TARGET BEFORE")
            print("-" * 72)
            print(
                f"payment_channels        : "
                f"{existing}"
            )

            if args.dry_run:
                print()
                print("VALIDATION")
                print("-" * 72)
                print(
                    "channel type             : OK"
                )
                print(
                    "connected status         : OK"
                )
                print(
                    "Telegram identifier      : OK"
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
                    "STOP: payment_channels "
                    "sudah berisi data."
                )

            if db.in_transaction():
                db.rollback()

            try:
                if args.replace:
                    db.execute(
                        delete(PaymentChannel)
                    )

                if rows:
                    db.execute(
                        insert(
                            PaymentChannel.__table__
                        ),
                        rows,
                    )

                actual = target_count(db)

                testimonial_actual = int(
                    db.scalar(
                        select(func.count())
                        .select_from(PaymentChannel)
                        .where(
                            PaymentChannel.purpose
                            == PaymentChannelPurpose.TESTIMONIAL
                        )
                    )
                    or 0
                )

                connected_actual = int(
                    db.scalar(
                        select(func.count())
                        .select_from(PaymentChannel)
                        .where(
                            PaymentChannel.purpose
                            == PaymentChannelPurpose.CONNECTED
                        )
                    )
                    or 0
                )

                print()
                print("IMPORT")
                print("-" * 72)
                print(
                    f"payment_channels        : "
                    f"{len(rows)} inserted"
                )

                print()
                print("VERIFY")
                print("-" * 72)
                print(
                    f"total expected={len(rows)} "
                    f"target={actual}"
                )
                print(
                    "testimonial "
                    f"expected={len(testimonial_rows)} "
                    f"target={testimonial_actual}"
                )
                print(
                    "connected   "
                    f"expected={len(connected_rows)} "
                    f"target={connected_actual}"
                )

                if actual != len(rows):
                    raise RuntimeError(
                        "total channel count mismatch."
                    )

                if (
                    testimonial_actual
                    != len(testimonial_rows)
                ):
                    raise RuntimeError(
                        "testimonial count mismatch."
                    )

                if (
                    connected_actual
                    != len(connected_rows)
                ):
                    raise RuntimeError(
                        "connected count mismatch."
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
        print("BATCH 3 IMPORT SELESAI.")
        print("=" * 72)

    finally:
        sqlite_db.close()


if __name__ == "__main__":
    main()
