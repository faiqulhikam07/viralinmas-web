from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import engine
from app.models import (
    PersonalInviteLink,
    VipPackage,
)


DEV_USER_ID = 990000001

DEV_INVITE_LINK = (
    "https://t.me/+DEV-PERSONAL-"
    "990000001-PACKAGE"
)


def verify_dev_database() -> None:
    if (
        engine.url.database
        != "viralinmas_dev"
    ):
        raise SystemExit(
            "STOP: script hanya boleh "
            "berjalan di viralinmas_dev."
        )


def main() -> None:
    verify_dev_database()

    with Session(engine) as db:
        package = db.scalar(
            select(VipPackage)
            .where(
                VipPackage.nama.ilike(
                    "DEV Test Package%"
                )
            )
            .order_by(
                VipPackage.id.desc()
            )
        )

        if package is None:
            raise SystemExit(
                "STOP: DEV Test Package "
                "tidak ditemukan."
            )

        if package.group_id is None:
            raise SystemExit(
                "STOP: DEV Test Package "
                "belum mempunyai group_id."
            )

        existing = db.scalar(
            select(
                PersonalInviteLink
            )
            .where(
                PersonalInviteLink.user_id
                == DEV_USER_ID,

                PersonalInviteLink.package_id
                == package.id,
            )
        )

        print("=" * 70)
        print(
            "VIRALINMAS PERSONAL "
            "INVITE LINK DEV SEED"
        )
        print("=" * 70)

        print(
            "Database   :",
            engine.url.database,
        )

        print(
            "User ID    :",
            DEV_USER_ID,
        )

        print(
            "Package ID :",
            package.id,
        )

        print(
            "Package    :",
            package.nama,
        )

        print(
            "Chat ID    :",
            package.group_id,
        )

        print()

        if existing is not None:
            print(
                "RESULT     : EXISTING"
            )

            print(
                "Link ID    :",
                existing.id,
            )

            print(
                "Invite Link:",
                existing.invite_link,
            )

            print(
                "Retired    :",
                existing.is_retired,
            )

            print()

            print(
                "Tidak dibuat link kedua."
            )

            return

        link = PersonalInviteLink(
            user_id=DEV_USER_ID,

            package_id=package.id,

            chat_id=package.group_id,

            invite_link=(
                f"{DEV_INVITE_LINK}-"
                f"{package.id}"
            ),

            telegram_name=(
                f"dev-p{package.id}-"
                f"u{DEV_USER_ID}"
            ),

            creates_join_request=True,

            is_retired=False,

            retired_reason=None,

            retired_at=None,

            last_used_at=None,

            created_by=1,

            source="dev_test",
        )

        try:
            db.add(
                link
            )

            db.commit()

            db.refresh(
                link
            )

        except Exception:
            db.rollback()
            raise

        print(
            "RESULT     : CREATED"
        )

        print(
            "Link ID    :",
            link.id,
        )

        print(
            "Invite Link:",
            link.invite_link,
        )

        print(
            "Join Req   :",
            link.creates_join_request,
        )

        print(
            "Retired    :",
            link.is_retired,
        )

        print()

        print(
            "Telegram API Called: False"
        )


if __name__ == "__main__":
    main()