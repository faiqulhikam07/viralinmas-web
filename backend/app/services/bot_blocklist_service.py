from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import BotBlocklist


def get_blocklist_record(
    db: Session,
    *,
    user_id: int,
) -> BotBlocklist | None:
    """
    Ambil record blocklist berdasarkan Telegram User ID.

    Record tetap tersedia walaupun user
    sudah pernah di-unblock.
    """

    return db.scalar(
        select(BotBlocklist)
        .where(
            BotBlocklist.user_id
            == user_id
        )
        .limit(1)
    )


def get_active_block(
    db: Session,
    *,
    user_id: int,
) -> BotBlocklist | None:
    """
    Ambil record hanya jika user sedang diblokir.
    """

    return db.scalar(
        select(BotBlocklist)
        .where(
            BotBlocklist.user_id
            == user_id,
            BotBlocklist.is_blocked
            .is_(True),
        )
        .limit(1)
    )


def is_user_blocked(
    db: Session,
    *,
    user_id: int,
) -> bool:
    """
    True  = user sedang diblokir dari bot.
    False = user tidak diblokir.
    """

    block = get_active_block(
        db,
        user_id=user_id,
    )

    return block is not None


def block_user(
    db: Session,
    *,
    user_id: int,
    reason: str,
    username_snapshot: str | None = None,
    blocked_by: int | None = None,
    source: str = "payment",
) -> BotBlocklist:
    """
    Block Telegram User ID.

    Jika record belum ada:
    -> buat record baru.

    Jika pernah di-unblock:
    -> aktifkan kembali record yang sama.

    Jika sudah blocked:
    -> record tetap sama dan data terbaru
       dapat diperbarui.

    Function hanya flush.
    Commit dilakukan caller supaya nanti
    bisa digabung atomik dengan audit log.
    """

    clean_reason = reason.strip()

    if not clean_reason:
        raise ValueError(
            "Block reason wajib diisi."
        )

    clean_username = None

    if username_snapshot:
        clean_username = (
            username_snapshot
            .strip()
            .lstrip("@")
            or None
        )

    now = datetime.now(
        timezone.utc
    )

    record = get_blocklist_record(
        db,
        user_id=user_id,
    )

    if record is None:
        record = BotBlocklist(
            user_id=user_id,

            username_snapshot=(
                clean_username
            ),

            reason=clean_reason,

            is_blocked=True,

            blocked_by=blocked_by,

            blocked_at=now,

            unblocked_by=None,

            unblocked_at=None,

            source=source,
        )

        db.add(record)

    else:
        record.is_blocked = True

        record.reason = (
            clean_reason
        )

        if clean_username is not None:
            record.username_snapshot = (
                clean_username
            )

        record.blocked_by = (
            blocked_by
        )

        record.blocked_at = now

        record.unblocked_by = None
        record.unblocked_at = None

        record.source = source

    db.flush()

    return record


def unblock_user(
    db: Session,
    *,
    user_id: int,
    unblocked_by: int | None = None,
) -> BotBlocklist:
    """
    Unblock Telegram User ID.

    Record tidak dihapus.

    Jika user memang sedang blocked:
    -> is_blocked = False
    -> unblocked_at diisi.

    Jika sudah unblock:
    -> dibuat idempotent, record dikembalikan
       tanpa membuat record baru.

    Function hanya flush.
    Commit dilakukan caller.
    """

    record = get_blocklist_record(
        db,
        user_id=user_id,
    )

    if record is None:
        raise ValueError(
            "User tidak mempunyai "
            "record blocklist."
        )

    if not record.is_blocked:
        return record

    record.is_blocked = False

    record.unblocked_by = (
        unblocked_by
    )

    record.unblocked_at = (
        datetime.now(
            timezone.utc
        )
    )

    db.flush()

    return record