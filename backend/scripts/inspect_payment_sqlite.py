import argparse
import hashlib
import sqlite3
from pathlib import Path


CORE_TABLES = [
    "users",
    "vip_packages",
    "transactions",
    "transaction_items",
    "member_links",
    "manual_claims",
    "vip_entitlements",
]


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()

    with path.open("rb") as file:
        while chunk := file.read(1024 * 1024):
            digest.update(chunk)

    return digest.hexdigest()


def table_exists(conn: sqlite3.Connection, table: str) -> bool:
    row = conn.execute(
        """
        SELECT 1
        FROM sqlite_master
        WHERE type = 'table'
          AND name = ?
        LIMIT 1
        """,
        (table,),
    ).fetchone()

    return row is not None


def table_count(conn: sqlite3.Connection, table: str) -> int:
    return int(
        conn.execute(
            f'SELECT COUNT(*) FROM "{table}"'
        ).fetchone()[0]
    )


def columns(conn: sqlite3.Connection, table: str) -> list[str]:
    return [
        row["name"]
        for row in conn.execute(
            f'PRAGMA table_info("{table}")'
        ).fetchall()
    ]


def scalar(conn: sqlite3.Connection, sql: str) -> int:
    return int(conn.execute(sql).fetchone()[0])


def date_range(
    conn: sqlite3.Connection,
    table: str,
    column: str,
):
    if not table_exists(conn, table):
        return None

    if column not in columns(conn, table):
        return None

    return conn.execute(
        f"""
        SELECT
            MIN("{column}") AS oldest,
            MAX("{column}") AS newest
        FROM "{table}"
        """
    ).fetchone()


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Preflight read-only database Payment Bot v11 "
            "sebelum import ke PostgreSQL."
        )
    )

    parser.add_argument(
        "source",
        help="Path file SQLite bot.db / copy database.",
    )

    args = parser.parse_args()

    source = Path(args.source).expanduser().resolve()

    if not source.exists():
        raise SystemExit(
            f"ERROR: File tidak ditemukan: {source}"
        )

    if not source.is_file():
        raise SystemExit(
            f"ERROR: Source bukan file: {source}"
        )

    print("=" * 70)
    print("VIRALINMAS PAYMENT V11 - SQLITE PREFLIGHT")
    print("=" * 70)

    print(f"Source : {source}")
    print(f"Size   : {source.stat().st_size:,} bytes")
    print(f"SHA256 : {file_sha256(source)}")
    print()

    uri = f"file:{source.as_posix()}?mode=ro"

    conn = sqlite3.connect(
        uri,
        uri=True,
    )

    conn.row_factory = sqlite3.Row

    try:
        integrity = conn.execute(
            "PRAGMA integrity_check"
        ).fetchone()[0]

        print(f"Integrity check : {integrity}")
        print()

        print("CORE TABLES")
        print("-" * 70)

        missing = []

        for table in CORE_TABLES:
            if not table_exists(conn, table):
                missing.append(table)
                print(f"{table:<22} MISSING")
                continue

            count = table_count(conn, table)

            print(
                f"{table:<22} {count:>8} rows"
            )

        print()

        if missing:
            print(
                "WARNING: Core table tidak lengkap:"
            )

            for table in missing:
                print(f"- {table}")

            print()

        print("COLUMN CHECK")
        print("-" * 70)

        required_columns = {
            "users": [
                "user_id",
                "first_name",
                "username",
                "join_date",
                "last_active",
            ],
            "vip_packages": [
                "id",
                "nama",
                "harga",
                "group_id",
                "link",
                "banner_file_id",
                "caption",
                "is_visible",
            ],
            "transactions": [
                "id",
                "user_id",
                "package_type",
                "package_label",
                "harga_bayar",
                "promo_used",
                "status",
                "created_at",
                "transaction_code",
                "source",
                "created_by",
                "proof_file_id",
            ],
            "transaction_items": [
                "id",
                "transaction_code",
                "package_id",
                "package_name_snapshot",
                "package_price_snapshot",
                "created_at",
            ],
            "member_links": [
                "id",
                "user_id",
                "username",
                "link",
                "chat_id",
                "group_name",
                "status",
                "promo",
                "join_date",
                "transaction_code",
                "package_id",
            ],
            "manual_claims": [
                "claim_code",
                "package_id",
                "package_name_snapshot",
                "amount",
                "owner_id",
                "customer_note",
                "status",
                "claimed_user_id",
                "transaction_code",
                "created_at",
                "updated_at",
            ],
            "vip_entitlements": [
                "id",
                "user_id",
                "package_id",
                "source",
                "source_ref",
                "status",
                "approved_by",
                "note",
                "created_at",
                "updated_at",
            ],
        }

        schema_problem = False

        for table, required in required_columns.items():
            if not table_exists(conn, table):
                continue

            actual = set(columns(conn, table))

            missing_columns = [
                column
                for column in required
                if column not in actual
            ]

            if missing_columns:
                schema_problem = True

                print(
                    f"{table}: missing "
                    f"{', '.join(missing_columns)}"
                )
            else:
                print(f"{table}: OK")

        print()
        print("DATA CONSISTENCY")
        print("-" * 70)

        if table_exists(conn, "transactions"):
            duplicate_codes = scalar(
                conn,
                """
                SELECT COUNT(*)
                FROM (
                    SELECT transaction_code
                    FROM transactions
                    WHERE transaction_code IS NOT NULL
                      AND TRIM(transaction_code) <> ''
                    GROUP BY transaction_code
                    HAVING COUNT(*) > 1
                )
                """,
            )

            duplicate_active = scalar(
                conn,
                """
                SELECT COUNT(*)
                FROM (
                    SELECT user_id
                    FROM transactions
                    WHERE user_id IS NOT NULL
                      AND status IN (
                          'pending',
                          'processing'
                      )
                    GROUP BY user_id
                    HAVING COUNT(*) > 1
                )
                """,
            )

            print(
                "Duplicate transaction_code       : "
                f"{duplicate_codes}"
            )

            print(
                "User dengan >1 transaksi aktif  : "
                f"{duplicate_active}"
            )

        if table_exists(conn, "member_links"):
            member_columns = set(
                columns(conn, "member_links")
            )

            if {
                "transaction_code",
                "package_id",
            }.issubset(member_columns):
                duplicate_provisioning = scalar(
                    conn,
                    """
                    SELECT COUNT(*)
                    FROM (
                        SELECT
                            transaction_code,
                            package_id
                        FROM member_links
                        WHERE transaction_code
                                  IS NOT NULL
                          AND TRIM(transaction_code)
                                  <> ''
                          AND package_id IS NOT NULL
                          AND status = 'Aktif'
                        GROUP BY
                            transaction_code,
                            package_id
                        HAVING COUNT(*) > 1
                    )
                    """,
                )

                print(
                    "Duplicate active provisioning : "
                    f"{duplicate_provisioning}"
                )

        if (
            table_exists(conn, "transaction_items")
            and table_exists(conn, "transactions")
        ):
            orphan_items = scalar(
                conn,
                """
                SELECT COUNT(*)
                FROM transaction_items ti
                LEFT JOIN transactions t
                  ON t.transaction_code =
                     ti.transaction_code
                WHERE t.id IS NULL
                """,
            )

            print(
                "Orphan transaction_items        : "
                f"{orphan_items}"
            )

        if (
            table_exists(conn, "vip_entitlements")
            and table_exists(conn, "users")
        ):
            orphan_entitlement_users = scalar(
                conn,
                """
                SELECT COUNT(*)
                FROM vip_entitlements e
                LEFT JOIN users u
                  ON u.user_id = e.user_id
                WHERE u.user_id IS NULL
                """,
            )

            print(
                "Entitlement tanpa users row     : "
                f"{orphan_entitlement_users}"
            )

        if (
            table_exists(conn, "vip_entitlements")
            and table_exists(conn, "vip_packages")
        ):
            orphan_entitlement_packages = scalar(
                conn,
                """
                SELECT COUNT(*)
                FROM vip_entitlements e
                LEFT JOIN vip_packages p
                  ON p.id = e.package_id
                WHERE p.id IS NULL
                """,
            )

            print(
                "Entitlement tanpa package       : "
                f"{orphan_entitlement_packages}"
            )

        print()
        print("STATUS BREAKDOWN")
        print("-" * 70)

        status_tables = [
            ("transactions", "status"),
            ("member_links", "status"),
            ("manual_claims", "status"),
            ("vip_entitlements", "status"),
        ]

        for table, column in status_tables:
            if not table_exists(conn, table):
                continue

            print(f"{table}:")

            rows = conn.execute(
                f"""
                SELECT
                    COALESCE("{column}", '<NULL>') AS value,
                    COUNT(*) AS total
                FROM "{table}"
                GROUP BY "{column}"
                ORDER BY total DESC
                """
            ).fetchall()

            for row in rows:
                print(
                    f"  {row['value']:<20} "
                    f"{row['total']}"
                )

        print()
        print("DATE RANGE")
        print("-" * 70)

        date_fields = [
            ("users", "join_date"),
            ("users", "last_active"),
            ("transactions", "created_at"),
            ("member_links", "join_date"),
            ("manual_claims", "created_at"),
            ("vip_entitlements", "created_at"),
        ]

        for table, column in date_fields:
            row = date_range(
                conn,
                table,
                column,
            )

            if row is None:
                continue

            print(
                f"{table}.{column}: "
                f"{row['oldest']} -> "
                f"{row['newest']}"
            )

        print()
        print("=" * 70)

        if integrity != "ok":
            print(
                "RESULT: STOP - SQLite integrity check gagal."
            )
        elif missing:
            print(
                "RESULT: REVIEW - ada core table yang hilang."
            )
        elif schema_problem:
            print(
                "RESULT: REVIEW - schema belum sesuai Payment v11 final."
            )
        else:
            print(
                "RESULT: PREFLIGHT SELESAI - belum ada data yang diubah."
            )

        print("=" * 70)

    finally:
        conn.close()


if __name__ == "__main__":
    main()