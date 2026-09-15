import argparse
import hashlib
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from sqlalchemy import delete, func, insert, select, text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import engine
from app.models import (
    ManualClaim,
    MemberLink,
    PaymentTransaction,
    PaymentUser,
    TransactionItem,
    VipEntitlement,
    VipPackage,
)

from scripts.payment_import_normalization import (
    normalize_payment_import,
)


TABLES = [
    (
        "users",
        PaymentUser,
        {"join_date", "last_active"},
    ),
    (
        "vip_packages",
        VipPackage,
        set(),
    ),
    (
        "transactions",
        PaymentTransaction,
        {"created_at"},
    ),
    (
        "transaction_items",
        TransactionItem,
        {"created_at"},
    ),
    (
        "member_links",
        MemberLink,
        {"join_date"},
    ),
    (
        "manual_claims",
        ManualClaim,
        {"created_at", "updated_at"},
    ),
    (
        "vip_entitlements",
        VipEntitlement,
        {"created_at", "updated_at"},
    ),
]


DELETE_ORDER = [
    ManualClaim,
    MemberLink,
    VipEntitlement,
    TransactionItem,
    PaymentTransaction,
    VipPackage,
    PaymentUser,
]


SERIAL_TABLES = [
    "vip_packages",
    "transactions",
    "transaction_items",
    "member_links",
    "vip_entitlements",
]


# B12 rehearsal identity.
# Disposable local PostgreSQL ONLY.
# Never a production/dev/staging alias.
B12_REHEARSAL_DATABASE = "viralinmas_b12_test"
B12_REHEARSAL_USER = "viralinmas_b12"
B12_REHEARSAL_HOSTS = frozenset(
    {
        "localhost",
        "127.0.0.1",
    }
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()

    with path.open("rb") as file:
        while chunk := file.read(1024 * 1024):
            digest.update(chunk)

    return digest.hexdigest()


def parse_datetime(
    value,
    naive_timezone: ZoneInfo,
):
    if value is None:
        return None

    if isinstance(value, datetime):
        parsed = value
    else:
        raw = str(value).strip()

        if not raw:
            return None

        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"

        parsed = datetime.fromisoformat(raw)

    if parsed.tzinfo is None:
        parsed = parsed.replace(
            tzinfo=naive_timezone
        )

    return parsed.astimezone(timezone.utc)


def sqlite_table_exists(
    conn: sqlite3.Connection,
    table_name: str,
) -> bool:
    row = conn.execute(
        """
        SELECT 1
        FROM sqlite_master
        WHERE type = 'table'
          AND name = ?
        LIMIT 1
        """,
        (table_name,),
    ).fetchone()

    return row is not None


def read_rows(
    conn: sqlite3.Connection,
    table_name: str,
    model,
    datetime_fields: set[str],
    naive_timezone: ZoneInfo,
):
    target_columns = {
        column.name
        for column in model.__table__.columns
    }

    rows = conn.execute(
        f'SELECT * FROM "{table_name}"'
    ).fetchall()

    result = []

    for row in rows:
        data = {}

        for key in row.keys():
            if key not in target_columns:
                continue

            value = row[key]

            if key in datetime_fields:
                value = parse_datetime(
                    value,
                    naive_timezone,
                )

            data[key] = value

        result.append(data)

    return result


def target_count(
    db: Session,
    model,
) -> int:
    return int(
        db.scalar(
            select(func.count())
            .select_from(model)
        )
        or 0
    )


def reset_sequence(
    db: Session,
    table_name: str,
):
    db.execute(
        text(
            f"""
            SELECT setval(
                pg_get_serial_sequence(
                    '{table_name}',
                    'id'
                ),
                COALESCE(
                    (
                        SELECT MAX(id)
                        FROM {table_name}
                    ),
                    1
                ),
                EXISTS(
                    SELECT 1
                    FROM {table_name}
                )
            )
            """
        )
    )


def is_b12_rehearsal_target() -> bool:
    url = engine.url

    return bool(
        url.drivername.startswith("postgresql")
        and url.database == B12_REHEARSAL_DATABASE
        and url.username == B12_REHEARSAL_USER
        and url.host in B12_REHEARSAL_HOSTS
    )


def verify_target_database(
    *,
    replace: bool = False,
    dry_run: bool = False,
):
    database_name = engine.url.database

    if not engine.url.drivername.startswith(
        "postgresql"
    ):
        raise SystemExit(
            "STOP: target bukan PostgreSQL."
        )

    if is_b12_rehearsal_target():
        if settings.app_env != "test":
            raise SystemExit(
                "STOP: B12 rehearsal hanya boleh "
                "dengan APP_ENV='test'. "
                f"Target={database_name!r}, "
                f"APP_ENV={settings.app_env!r}"
            )

        return

    fixed_targets = {
        "viralinmas_dev": "development",
        "viralinmas_staging": "staging",
    }

    expected_env = fixed_targets.get(
        database_name
    )

    if expected_env is not None:
        if settings.app_env != expected_env:
            raise SystemExit(
                "STOP: APP_ENV tidak sesuai "
                "dengan target database. "
                f"Database={database_name!r}, "
                f"APP_ENV={settings.app_env!r}, "
                f"expected={expected_env!r}"
            )

        return

    production_database = (
        settings
        .payment_import_production_database
        .strip()
    )

    if settings.app_env != "production":
        raise SystemExit(
            "STOP: database di luar DEV/STAGING "
            "hanya boleh digunakan dengan "
            "APP_ENV='production'. "
            f"Target={database_name!r}, "
            f"APP_ENV={settings.app_env!r}"
        )

    if not production_database:
        raise SystemExit(
            "STOP: "
            "PAYMENT_IMPORT_PRODUCTION_DATABASE "
            "belum dikonfigurasi."
        )

    if database_name != production_database:
        raise SystemExit(
            "STOP: target production tidak cocok "
            "dengan database production yang "
            "dikonfigurasi. "
            f"Target={database_name!r}"
        )

    if replace:
        raise SystemExit(
            "STOP: --replace DILARANG "
            "pada production."
        )

    if (
        not dry_run
        and not (
            settings
            .payment_import_allow_production
        )
    ):
        raise SystemExit(
            "STOP: production import terkunci. "
            "PAYMENT_IMPORT_ALLOW_PRODUCTION "
            "harus true hanya saat cutover window."
        )


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Import COPY SQLite Payment v11 "
            "ke PostgreSQL DEV."
        )
    )

    parser.add_argument(
        "source",
        help="Path copy bot.db.",
    )

    parser.add_argument(
        "--naive-timezone",
        required=True,
        help=(
            "Timezone timestamp SQLite tanpa offset. "
            "Contoh: Asia/Jakarta atau UTC."
        ),
    )

    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validasi tanpa mengubah PostgreSQL.",
    )

    parser.add_argument(
        "--replace",
        action="store_true",
        help=(
            "Hapus data Payment DEV yang ada "
            "sebelum import."
        ),
    )

    args = parser.parse_args()

    source = Path(
        args.source
    ).expanduser().resolve()

    if not source.exists():
        raise SystemExit(
            f"STOP: Source tidak ditemukan: {source}"
        )

    if not source.is_file():
        raise SystemExit(
            f"STOP: Source bukan file: {source}"
        )

    try:
        naive_timezone = ZoneInfo(
            args.naive_timezone
        )
    except Exception as exc:
        raise SystemExit(
            "STOP: timezone tidak valid: "
            f"{args.naive_timezone}"
        ) from exc

    verify_target_database(
        replace=args.replace,
        dry_run=args.dry_run,
    )

    print("=" * 72)
    print(
        "VIRALINMAS PAYMENT V11 "
        "SQLITE -> POSTGRESQL DEV"
    )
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
    print(
        f"Replace         : "
        f"{args.replace}"
    )
    print()

    uri = (
        f"file:{source.as_posix()}?mode=ro"
    )

    sqlite_conn = sqlite3.connect(
        uri,
        uri=True,
    )

    sqlite_conn.row_factory = sqlite3.Row

    try:
        integrity = sqlite_conn.execute(
            "PRAGMA integrity_check"
        ).fetchone()[0]

        if integrity != "ok":
            raise SystemExit(
                "STOP: SQLite integrity_check "
                f"gagal: {integrity}"
            )

        print("SQLite integrity : ok")
        print()

        imported_data = {}

        print("SOURCE")
        print("-" * 72)

        for (
            table_name,
            model,
            datetime_fields,
        ) in TABLES:
            if not sqlite_table_exists(
                sqlite_conn,
                table_name,
            ):
                raise SystemExit(
                    "STOP: table source tidak ada: "
                    f"{table_name}"
                )

            rows = read_rows(
                sqlite_conn,
                table_name,
                model,
                datetime_fields,
                naive_timezone,
            )

            imported_data[
                table_name
            ] = rows

            print(
                f"{table_name:<22} "
                f"{len(rows):>8} rows"
            )

        normalization = normalize_payment_import(
            imported_data,
        )

        print()
        print("NORMALIZATION")
        print("-" * 72)
        print(
            "member_links total       : "
            f"{normalization['member_links_total']}"
        )
        print(
            "package_id reconstructed : "
            f"{normalization['member_links_normalized']}"
        )
        print(
            "legacy tetap NULL        : "
            f"{normalization['member_links_legacy_unmatched']}"
        )
        print(
            "ambiguous links          : "
            f"{normalization['member_links_ambiguous']}"
        )
        print(
            "source users             : "
            f"{normalization['source_users']}"
        )
        print(
            "recovered users          : "
            f"{normalization['recovered_users']}"
        )
        print(
            "users ready              : "
            f"{normalization['users_ready']}"
        )
        print(
            "orphan entitlement before: "
            f"{normalization['orphan_entitlements_before']}"
        )
        print(
            "unresolved after         : "
            f"{normalization['unresolved_entitlements_after']}"
        )
        print(
            "username recovered exact : "
            f"{normalization['recovered_username_exact']}"
        )
        print(
            "username ambiguous       : "
            f"{normalization['recovered_username_ambiguous']}"
        )

        print()

        with Session(engine) as db:
            print("TARGET BEFORE")
            print("-" * 72)

            existing_rows = 0

            for (
                table_name,
                model,
                _,
            ) in TABLES:
                total = target_count(
                    db,
                    model,
                )

                existing_rows += total

                print(
                    f"{table_name:<22} "
                    f"{total:>8} rows"
                )

            print()

            if args.dry_run:
                print(
                    "DRY RUN selesai."
                )

                print(
                    "Tidak ada data PostgreSQL "
                    "yang diubah."
                )

                if existing_rows:
                    print()

                    print(
                        "CATATAN: target sudah "
                        "berisi data."
                    )

                    print(
                        "Untuk menggantinya saat "
                        "import gunakan --replace."
                    )

                return

            if (
                existing_rows
                and not args.replace
            ):
                raise SystemExit(
                    "STOP: Payment DEV masih "
                    "berisi data. "
                    "Gunakan --replace jika memang "
                    "ingin menggantinya."
                )

            # SELECT pada TARGET BEFORE membuat
            # implicit transaction di SQLAlchemy.
            # Tutup transaction read tersebut dulu.
            if db.in_transaction():
                db.rollback()

            print("IMPORT")
            print("-" * 72)

            try:
                if args.replace:
                    for model in DELETE_ORDER:
                        db.execute(
                            delete(model)
                        )

                for (
                    table_name,
                    model,
                    _,
                ) in TABLES:
                    rows = imported_data[
                        table_name
                    ]

                    if rows:
                        db.execute(
                            insert(
                                model.__table__
                            ),
                            rows,
                        )

                    print(
                        f"{table_name:<22} "
                        f"{len(rows):>8} inserted"
                    )

                for table_name in SERIAL_TABLES:
                    reset_sequence(
                        db,
                        table_name,
                    )

                print()
                print("VERIFY")
                print("-" * 72)

                for (
                    table_name,
                    model,
                    _,
                ) in TABLES:
                    expected = len(
                        imported_data[
                            table_name
                        ]
                    )

                    actual = target_count(
                        db,
                        model,
                    )

                    print(
                        f"{table_name:<22} "
                        f"source={expected:<8} "
                        f"target={actual:<8}"
                    )

                    if expected != actual:
                        raise RuntimeError(
                            "Count mismatch "
                            f"{table_name}: "
                            f"{expected} != "
                            f"{actual}"
                        )

                db.commit()

            except Exception:
                db.rollback()

                print()
                print(
                    "IMPORT GAGAL. "
                    "Transaction di-rollback."
                )

                raise

        print()
        print("=" * 72)
        print(
            "IMPORT SELESAI DAN "
            "COUNT TERVERIFIKASI."
        )
        print("=" * 72)

    finally:
        sqlite_conn.close()


if __name__ == "__main__":
    main()