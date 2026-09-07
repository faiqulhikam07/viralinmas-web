import argparse
import json
import sqlite3
from pathlib import Path
from zoneinfo import ZoneInfo

from sqlalchemy import delete, func, insert, select
from sqlalchemy.orm import Session

from app.db.session import engine
from app.models import (
    Promo,
    PromoReservation,
    RejoinPending,
)
from scripts.import_payment_sqlite import (
    parse_datetime,
    sha256,
    verify_target_database,
)


def count_target(db: Session, model) -> int:
    return int(
        db.scalar(
            select(func.count()).select_from(model)
        )
        or 0
    )


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Import Payment non-core Batch 1 "
            "SQLite -> PostgreSQL DEV."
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

    source = Path(args.source).expanduser().resolve()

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

    uri = f"file:{source.as_posix()}?mode=ro"

    sqlite_db = sqlite3.connect(
        uri,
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

        promos = [
            dict(row)
            for row in sqlite_db.execute("""
                SELECT
                    kode,
                    kuota,
                    terpakai,
                    harga,
                    persen,
                    type
                FROM promos
            """).fetchall()
        ]

        promo_reservations = []

        for row in sqlite_db.execute("""
            SELECT
                transaction_code,
                promo_code,
                user_id,
                status,
                created_at,
                updated_at
            FROM promo_reservations
        """).fetchall():
            data = dict(row)

            data["created_at"] = parse_datetime(
                data.get("created_at"),
                naive_timezone,
            )

            data["updated_at"] = parse_datetime(
                data.get("updated_at"),
                naive_timezone,
            )

            promo_reservations.append(data)

        rejoin_pending = []

        for row in sqlite_db.execute("""
            SELECT
                user_id,
                data_json,
                created_at,
                updated_at
            FROM rejoin_pending
        """).fetchall():
            try:
                payload = json.loads(
                    row["data_json"]
                )
            except Exception as exc:
                raise SystemExit(
                    "STOP: rejoin_pending punya "
                    "JSON invalid."
                ) from exc

            if not isinstance(payload, dict):
                raise SystemExit(
                    "STOP: rejoin_pending data_json "
                    "bukan JSON object."
                )

            rejoin_pending.append(
                {
                    "user_id": row["user_id"],
                    "data": payload,
                    "created_at": parse_datetime(
                        row["created_at"],
                        naive_timezone,
                    ),
                    "updated_at": parse_datetime(
                        row["updated_at"],
                        naive_timezone,
                    ),
                }
            )

        promo_codes = {
            str(row["kode"]).strip()
            for row in promos
        }

        if len(promo_codes) != len(promos):
            raise SystemExit(
                "STOP: kode promo tidak unik."
            )

        for promo in promos:
            if promo["type"] not in {
                "fixed",
                "percent",
            }:
                raise SystemExit(
                    "STOP: type promo tidak valid."
                )

            for field in (
                "kuota",
                "terpakai",
                "harga",
            ):
                value = promo.get(field)

                if value is not None and value < 0:
                    raise SystemExit(
                        f"STOP: {field} promo negatif."
                    )

            persen = promo.get("persen")

            if (
                persen is not None
                and not 0 <= persen <= 100
            ):
                raise SystemExit(
                    "STOP: persen promo di luar "
                    "range 0-100."
                )

        print("=" * 72)
        print("PAYMENT NON-CORE BATCH 1")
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
        print("SQLite integrity : ok")

        print()
        print("SOURCE")
        print("-" * 72)
        print(
            f"{'promos':<22} "
            f"{len(promos):>8} rows"
        )
        print(
            f"{'promo_reservations':<22} "
            f"{len(promo_reservations):>8} rows"
        )
        print(
            f"{'rejoin_pending':<22} "
            f"{len(rejoin_pending):>8} rows"
        )

        with Session(engine) as db:
            models = [
                ("promos", Promo, promos),
                (
                    "promo_reservations",
                    PromoReservation,
                    promo_reservations,
                ),
                (
                    "rejoin_pending",
                    RejoinPending,
                    rejoin_pending,
                ),
            ]

            print()
            print("TARGET BEFORE")
            print("-" * 72)

            existing = 0

            for name, model, _ in models:
                total = count_target(
                    db,
                    model,
                )
                existing += total

                print(
                    f"{name:<22} "
                    f"{total:>8} rows"
                )

            if args.dry_run:
                print()
                print("VALIDATION")
                print("-" * 72)
                print(
                    "Promo unique/type/range : OK"
                )
                print(
                    "Rejoin JSON object      : OK"
                )
                print()
                print("DRY RUN selesai.")
                print(
                    "Tidak ada data PostgreSQL "
                    "yang diubah."
                )
                return

            if existing and not args.replace:
                raise SystemExit(
                    "STOP: target Batch 1 sudah "
                    "berisi data."
                )

            if db.in_transaction():
                db.rollback()

            try:
                if args.replace:
                    db.execute(
                        delete(RejoinPending)
                    )
                    db.execute(
                        delete(PromoReservation)
                    )
                    db.execute(
                        delete(Promo)
                    )

                print()
                print("IMPORT")
                print("-" * 72)

                for name, model, rows in models:
                    if rows:
                        db.execute(
                            insert(model.__table__),
                            rows,
                        )

                    print(
                        f"{name:<22} "
                        f"{len(rows):>8} inserted"
                    )

                print()
                print("VERIFY")
                print("-" * 72)

                for name, model, rows in models:
                    expected = len(rows)
                    actual = count_target(
                        db,
                        model,
                    )

                    print(
                        f"{name:<22} "
                        f"source={expected:<5} "
                        f"target={actual:<5}"
                    )

                    if expected != actual:
                        raise RuntimeError(
                            f"Count mismatch {name}"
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
        print("BATCH 1 IMPORT SELESAI.")
        print("=" * 72)

    finally:
        sqlite_db.close()


if __name__ == "__main__":
    main()
