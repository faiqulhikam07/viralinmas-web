from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import PersonalInviteLink, VipPackage
from app.services.telegram_api_client import TelegramApiClient


class PaymentPersonalInviteError(Exception):
    pass


@dataclass(frozen=True)
class PersonalInviteProvisionResult:
    record: PersonalInviteLink
    reused: bool
    telegram_created: bool


def validate_existing_personal_invite(
    record: PersonalInviteLink,
    *,
    chat_id: int,
) -> None:
    if record.is_retired:
        raise PaymentPersonalInviteError(
            "Personal invite link user/package sudah retired dan tidak boleh diaktifkan ulang otomatis."
        )
    if int(record.chat_id) != int(chat_id):
        raise PaymentPersonalInviteError(
            "Personal invite link ditemukan tetapi chat_id berbeda dengan package saat ini."
        )
    if record.creates_join_request is not True:
        raise PaymentPersonalInviteError(
            "Personal invite link lama bukan join-request link; perlu migrasi manual."
        )


def _load_personal_invite(
    db: Session,
    *,
    user_id: int,
    package_id: int,
) -> PersonalInviteLink | None:
    return db.scalar(
        select(PersonalInviteLink)
        .where(
            PersonalInviteLink.user_id == int(user_id),
            PersonalInviteLink.package_id == int(package_id),
        )
        .limit(1)
    )


def _safe_revoke_temporary_link(
    client: TelegramApiClient,
    *,
    chat_id: int,
    invite_link: str,
) -> None:
    try:
        client.revoke_chat_invite_link(
            chat_id=chat_id,
            invite_link=invite_link,
        )
    except Exception:
        # Cleanup best-effort: the original persistence failure is more useful
        # to the caller. Operational audit can revoke orphan links later.
        pass


def provision_personal_invite(
    db: Session,
    *,
    client: TelegramApiClient,
    user_id: int,
    package: VipPackage,
    created_by: int | None,
    source: str = "payment",
) -> PersonalInviteProvisionResult:
    if user_id <= 0:
        raise PaymentPersonalInviteError("user_id tidak valid.")
    if package.id is None or int(package.id) <= 0:
        raise PaymentPersonalInviteError("package_id tidak valid.")
    if package.group_id is None or int(package.group_id) == 0:
        raise PaymentPersonalInviteError("group_id package tidak valid.")

    existing = _load_personal_invite(
        db,
        user_id=user_id,
        package_id=int(package.id),
    )
    if existing is not None:
        validate_existing_personal_invite(existing, chat_id=int(package.group_id))
        return PersonalInviteProvisionResult(existing, True, False)

    telegram_name = f"vm-u{user_id}-p{int(package.id)}"[:32]
    invite = client.create_chat_invite_link(
        chat_id=int(package.group_id),
        name=telegram_name,
        creates_join_request=True,
    )
    invite_link = str(invite.get("invite_link") or "").strip()
    if not invite_link:
        raise PaymentPersonalInviteError("Telegram tidak mengembalikan invite_link.")

    record = PersonalInviteLink(
        user_id=int(user_id),
        package_id=int(package.id),
        chat_id=int(package.group_id),
        invite_link=invite_link,
        telegram_name=telegram_name,
        creates_join_request=True,
        is_retired=False,
        created_by=created_by,
        source=source,
    )
    db.add(record)

    try:
        db.commit()
        db.refresh(record)
        return PersonalInviteProvisionResult(record, False, True)
    except IntegrityError:
        db.rollback()
        _safe_revoke_temporary_link(
            client,
            chat_id=int(package.group_id),
            invite_link=invite_link,
        )
        winner = _load_personal_invite(
            db,
            user_id=user_id,
            package_id=int(package.id),
        )
        if winner is None:
            raise PaymentPersonalInviteError(
                "Personal invite collision terjadi tetapi row pemenang tidak ditemukan."
            )
        validate_existing_personal_invite(winner, chat_id=int(package.group_id))
        return PersonalInviteProvisionResult(winner, True, False)
    except Exception:
        db.rollback()
        _safe_revoke_temporary_link(
            client,
            chat_id=int(package.group_id),
            invite_link=invite_link,
        )
        raise
