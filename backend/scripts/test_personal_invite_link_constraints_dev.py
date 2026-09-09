from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import engine
from app.models import PersonalInviteLink


DEV_USER_ID = 990000001
DEV_PACKAGE_ID = 6

OTHER_DEV_USER_ID = 990000002


def verify_dev_database() -> None:
    if engine.url.database != "viralinmas_dev":
        raise SystemExit(
            "STOP: test hanya boleh "
            "berjalan di viralinmas_dev."
        )


def get_existing_link() -> PersonalInviteLink:
    with Session(engine) as db:
        link = db.scalar(
            select(PersonalInviteLink)
            .where(
                PersonalInviteLink.user_id
                == DEV_USER_ID,
                PersonalInviteLink.package_id
                == DEV_PACKAGE_ID,
            )
        )

        if link is None:
            raise SystemExit(
                "STOP: personal link DEV "
                "belum ditemukan."
            )

        db.expunge(link)

        return link


def test_duplicate_user_package(
    existing: PersonalInviteLink,
) -> bool:
    with Session(engine) as db:
        duplicate = PersonalInviteLink(
            user_id=existing.user_id,
            package_id=existing.package_id,
            chat_id=existing.chat_id,

            invite_link=(
                "https://t.me/"
                "+DEV-DUPLICATE-USER-PACKAGE"
            ),

            telegram_name=(
                "dev-duplicate-user-package"
            ),

            creates_join_request=True,
            is_retired=False,

            source="constraint_test",
        )

        db.add(duplicate)

        try:
            db.flush()

        except IntegrityError:
            db.rollback()

            print(
                "[PASS] Duplicate user + package "
                "DITOLAK database."
            )

            return True

        db.rollback()

        print(
            "[FAIL] Duplicate user + package "
            "TERNYATA diterima."
        )

        return False


def test_duplicate_invite_link(
    existing: PersonalInviteLink,
) -> bool:
    with Session(engine) as db:
        duplicate = PersonalInviteLink(
            user_id=OTHER_DEV_USER_ID,
            package_id=existing.package_id,
            chat_id=existing.chat_id,

            invite_link=existing.invite_link,

            telegram_name=(
                "dev-duplicate-invite-link"
            ),

            creates_join_request=True,
            is_retired=False,

            source="constraint_test",
        )

        db.add(duplicate)

        try:
            db.flush()

        except IntegrityError:
            db.rollback()

            print(
                "[PASS] Invite link yang sama "
                "DITOLAK untuk user lain."
            )

            return True

        db.rollback()

        print(
            "[FAIL] Invite link yang sama "
            "TERNYATA diterima user lain."
        )

        return False


def main() -> None:
    verify_dev_database()

    existing = get_existing_link()

    print("=" * 70)
    print(
        "VIRALINMAS PERSONAL LINK "
        "DATABASE CONSTRAINT TEST"
    )
    print("=" * 70)

    print(
        "Existing Link ID :",
        existing.id,
    )

    print(
        "Owner User ID    :",
        existing.user_id,
    )

    print(
        "Package ID       :",
        existing.package_id,
    )

    print()

    test_1 = (
        test_duplicate_user_package(
            existing
        )
    )

    test_2 = (
        test_duplicate_invite_link(
            existing
        )
    )

    print()
    print("=" * 70)

    if test_1 and test_2:
        print(
            "RESULT: ALL CONSTRAINT TESTS PASSED"
        )
    else:
        print(
            "RESULT: CONSTRAINT TEST FAILED"
        )

    print(
        "Database changes : ROLLED BACK"
    )

    print(
        "Telegram API     : NOT CALLED"
    )


if __name__ == "__main__":
    main()