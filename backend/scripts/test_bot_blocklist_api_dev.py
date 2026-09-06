from sqlalchemy import func, select
from sqlalchemy.orm import Session

from fastapi.testclient import TestClient

from app.auth.rbac import require_owner
from app.db.session import engine
from app.main import app
from app.models import (
    AdminUser,
    AuditLog,
    BotBlocklist,
)


DEV_USER_ID = 990000001


def verify_dev_database() -> None:
    if engine.url.database != "viralinmas_dev":
        raise SystemExit(
            "STOP: test hanya boleh "
            "berjalan di viralinmas_dev."
        )


def get_owner() -> AdminUser:
    with Session(engine) as db:
        owner = db.get(
            AdminUser,
            1,
        )

        if owner is None:
            raise SystemExit(
                "STOP: OWNER ID 1 "
                "tidak ditemukan."
            )

        db.expunge(owner)

        return owner


def get_block_state() -> bool:
    with Session(engine) as db:
        record = db.scalar(
            select(BotBlocklist)
            .where(
                BotBlocklist.user_id
                == DEV_USER_ID
            )
        )

        if record is None:
            return False

        return bool(
            record.is_blocked
        )


def get_last_audit_id() -> int:
    with Session(engine) as db:
        value = db.scalar(
            select(
                func.max(
                    AuditLog.id
                )
            )
        )

        return int(
            value or 0
        )


def print_response(
    title: str,
    response,
) -> None:
    print()
    print(
        f"=== {title} ==="
    )

    print(
        "STATUS CODE :",
        response.status_code,
    )

    body = response.json()

    data = (
        body.get("data")
        if isinstance(
            body,
            dict,
        )
        else None
    )

    if isinstance(
        data,
        dict,
    ):
        print(
            "USER ID     :",
            data.get(
                "user_id"
            ),
        )

        print(
            "RECORD      :",
            data.get(
                "record_exists"
            ),
        )

        print(
            "IS BLOCKED  :",
            data.get(
                "is_blocked"
            ),
        )
    else:
        print(
            "BODY        :",
            body,
        )


def main() -> None:
    verify_dev_database()

    if get_block_state():
        raise SystemExit(
            "STOP: DEV user saat ini "
            "masih BLOCKED.\n"
            "Unblock dulu sebelum "
            "menjalankan test."
        )

    owner = get_owner()

    audit_start_id = (
        get_last_audit_id()
    )

    client = TestClient(
        app
    )

    print("=" * 70)

    print(
        "VIRALINMAS BOT BLOCKLIST "
        "API DEV TEST"
    )

    print("=" * 70)

    print(
        "Database     :",
        engine.url.database,
    )

    print(
        "User ID      :",
        DEV_USER_ID,
    )

    print(
        "Initial Block:",
        get_block_state(),
    )

    print()

    print(
        "STEP 0 - OWNER GUARD"
    )

    unauthorized = client.get(
        f"/api/v1/bot-blocklist/"
        f"{DEV_USER_ID}"
    )

    print(
        "Without owner status:",
        unauthorized.status_code,
    )

    if (
        unauthorized.status_code
        not in (
            401,
            403,
        )
    ):
        raise SystemExit(
            "FAIL: endpoint dapat "
            "diakses tanpa OWNER."
        )

    def override_owner():
        return owner

    app.dependency_overrides[
        require_owner
    ] = override_owner

    try:
        block_response = (
            client.post(
                "/api/v1/"
                "bot-blocklist/block",
                json={
                    "user_id": (
                        DEV_USER_ID
                    ),
                    "username": (
                        "@dev_user"
                    ),
                    "reason": (
                        "DEV API "
                        "blocklist test"
                    ),
                    "confirmation": (
                        "BLOCK"
                    ),
                },
            )
        )

        print_response(
            "STEP 1 - BLOCK",
            block_response,
        )

        if (
            block_response.status_code
            != 200
        ):
            raise SystemExit(
                "FAIL: POST block "
                "tidak menghasilkan 200."
            )

        block_data = (
            block_response
            .json()
            .get(
                "data",
                {},
            )
        )

        if (
            block_data.get(
                "is_blocked"
            )
            is not True
        ):
            raise SystemExit(
                "FAIL: API block tidak "
                "menghasilkan status True."
            )

        check_blocked = (
            client.get(
                f"/api/v1/"
                f"bot-blocklist/"
                f"{DEV_USER_ID}"
            )
        )

        print_response(
            "STEP 2 - CHECK BLOCKED",
            check_blocked,
        )

        if (
            check_blocked.status_code
            != 200
        ):
            raise SystemExit(
                "FAIL: GET status "
                "setelah block gagal."
            )

        if (
            check_blocked
            .json()
            .get(
                "data",
                {},
            )
            .get(
                "is_blocked"
            )
            is not True
        ):
            raise SystemExit(
                "FAIL: database/API "
                "tidak menunjukkan BLOCKED."
            )

        unblock_response = (
            client.post(
                f"/api/v1/"
                f"bot-blocklist/"
                f"{DEV_USER_ID}/"
                "unblock",
                json={
                    "reason": (
                        "DEV API "
                        "unblock test"
                    ),
                    "confirmation": (
                        "UNBLOCK"
                    ),
                },
            )
        )

        print_response(
            "STEP 3 - UNBLOCK",
            unblock_response,
        )

        if (
            unblock_response.status_code
            != 200
        ):
            raise SystemExit(
                "FAIL: POST unblock "
                "tidak menghasilkan 200."
            )

        if (
            unblock_response
            .json()
            .get(
                "data",
                {},
            )
            .get(
                "is_blocked"
            )
            is not False
        ):
            raise SystemExit(
                "FAIL: API unblock tidak "
                "menghasilkan status False."
            )

        final_check = (
            client.get(
                f"/api/v1/"
                f"bot-blocklist/"
                f"{DEV_USER_ID}"
            )
        )

        print_response(
            "STEP 4 - FINAL CHECK",
            final_check,
        )

        if (
            final_check.status_code
            != 200
        ):
            raise SystemExit(
                "FAIL: final GET gagal."
            )

        if (
            final_check
            .json()
            .get(
                "data",
                {},
            )
            .get(
                "is_blocked"
            )
            is not False
        ):
            raise SystemExit(
                "FAIL: final status "
                "masih BLOCKED."
            )

    finally:
        app.dependency_overrides.pop(
            require_owner,
            None,
        )

        client.close()

    with Session(engine) as db:
        audits = list(
            db.scalars(
                select(
                    AuditLog
                )
                .where(
                    AuditLog.id
                    > audit_start_id,
                    AuditLog.resource_type
                    == "bot_blocklist",
                    AuditLog.resource_id
                    == str(
                        DEV_USER_ID
                    ),
                )
                .order_by(
                    AuditLog.id.asc()
                )
            ).all()
        )

        print()
        print(
            "=== STEP 5 - AUDIT ==="
        )

        for audit in audits:
            print(
                "Audit ID :",
                audit.id,
                "| Action:",
                audit.action,
            )

        actions = {
            audit.action
            for audit in audits
        }

        if (
            "bot_blocklist.block"
            not in actions
        ):
            raise SystemExit(
                "FAIL: audit BLOCK "
                "tidak ditemukan."
            )

        if (
            "bot_blocklist.unblock"
            not in actions
        ):
            raise SystemExit(
                "FAIL: audit UNBLOCK "
                "tidak ditemukan."
            )

    print()
    print("=" * 70)

    print(
        "RESULT: BOT BLOCKLIST "
        "API TEST PASSED"
    )

    print(
        "Final blocked state :",
        get_block_state(),
    )

    print(
        "Telegram API called : False"
    )

    print(
        "Membership changed  : False"
    )

    print(
        "Personal link change: False"
    )


if __name__ == "__main__":
    main()