from urllib.parse import urlparse

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    AdminUser,
    AuditLog,
    PaymentChannel,
    PaymentChannelPurpose,
    PaymentChannelStatus,
    TelegramAction,
    TelegramChannelAccessType,
    VipPackage,
)
from app.schemas.payment_channels import (
    PaymentChannelCreate,
    PaymentChannelData,
    PaymentChannelDeleteRequest,
    PaymentChannelLifecycleUpdate,
    PaymentChannelUpdate,
)


NON_TERMINAL_ACTION_STATUSES = ("planned", "processing")

CHANNEL_DELETE_CONFIRMATION = "HAPUS"

CHANNEL_LIFECYCLE_CONFIRMATION = "CHANNEL"

HARD_DELETE_DISABLED_MESSAGE = (
    "Hard delete dinonaktifkan. Gunakan retire/inactive."
)


class PaymentChannelNotFoundError(
    Exception
):
    pass


class PaymentChannelConflictError(Exception):
    def __init__(self, message: str, blockers: list[str] | None = None):
        super().__init__(message)
        self.blockers = blockers or [message]


class PaymentChannelHardDeleteDisabledError(PaymentChannelConflictError):
    def __init__(self) -> None:
        super().__init__(HARD_DELETE_DISABLED_MESSAGE)


def channel_is_retired(row: PaymentChannel) -> bool:
    return row.status == PaymentChannelStatus.INACTIVE


def _audit_label(row: PaymentChannel) -> str:
    name = (row.name or "").strip()
    return name or f"#{row.id}"


def serialize_payment_channel(
    row: PaymentChannel,
) -> PaymentChannelData:
    return PaymentChannelData(
        id=row.id,
        name=row.name,
        purpose=row.purpose.value,
        access_type=row.access_type.value,
        chat_id=row.chat_id,
        username=row.username,
        link=row.link,
        status=row.status.value,
        last_checked_at=row.last_checked_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def list_payment_channels(
    db: Session,
) -> list[PaymentChannel]:
    return list(
        db.scalars(
            select(
                PaymentChannel
            ).order_by(
                PaymentChannel.id
            )
        ).all()
    )


def get_payment_channel(
    db: Session,
    channel_id: int,
    *,
    for_update: bool = False,
) -> PaymentChannel:
    query = select(PaymentChannel).where(
        PaymentChannel.id == channel_id
    )
    if for_update:
        query = query.with_for_update()
    row = db.scalar(query)

    if row is None:
        raise PaymentChannelNotFoundError()

    return row


def normalize_username_for_compare(
    value: str | None,
) -> str | None:
    if value is None:
        return None

    clean = value.strip()

    if clean.startswith("@"):
        clean = clean[1:]

    clean = clean.strip()
    if not clean:
        return None
    return clean.lower()


def normalize_channel_username(value: str | None) -> str | None:
    if value is None:
        return None
    clean = value.strip()
    if clean.startswith("@"):
        clean = clean[1:]
    clean = clean.strip()
    return clean or None


def normalize_channel_link(value: str | None) -> str | None:
    if value is None:
        return None
    clean = value.strip()
    return clean or None


def canonical_username_from_link(link: str | None) -> str | None:
    if link is None:
        return None
    clean = link.strip()
    if not clean:
        return None
    try:
        parsed = urlparse(clean if "://" in clean else f"https://{clean}")
    except Exception:
        return None
    host = (parsed.hostname or "").lower()
    if host not in {"t.me", "telegram.me"}:
        return None
    path = (parsed.path or "").strip("/")
    if not path or "/" in path or "?" in parsed.path:
        return None
    segment = path.split("/")[0].strip()
    if segment.startswith("+") or segment.startswith("joinchat"):
        return None
    if not segment:
        return None
    return segment.lower()


def canonical_channel_identity(
    *,
    chat_id: int | None,
    username: str | None,
    link: str | None,
) -> tuple[int | None, str | None]:
    normalized_chat_id: int | None = None
    if chat_id is not None:
        try:
            normalized_chat_id = int(chat_id)
        except (TypeError, ValueError):
            normalized_chat_id = None
        if normalized_chat_id == 0:
            normalized_chat_id = None

    normalized_username = normalize_username_for_compare(username)
    normalized_link = normalize_channel_link(link)

    if normalized_username is None and normalized_link:
        from_link = canonical_username_from_link(normalized_link)
        if from_link:
            normalized_username = from_link

    return normalized_chat_id, normalized_username


def channel_canonical_identity(
    channel: PaymentChannel,
) -> tuple[int | None, str | None]:
    return canonical_channel_identity(
        chat_id=channel.chat_id,
        username=channel.username,
        link=channel.link,
    )


def package_canonical_identity(
    package: VipPackage,
) -> tuple[int | None, str | None]:
    return canonical_channel_identity(
        chat_id=package.group_id,
        username=None,
        link=package.link,
    )


def identities_match(
    left: tuple[int | None, str | None],
    right: tuple[int | None, str | None],
) -> bool:
    left_chat, left_username = left
    right_chat, right_username = right
    if (
        left_chat is not None
        and right_chat is not None
        and left_chat == right_chat
    ):
        return True
    if (
        left_username is not None
        and right_username is not None
        and left_username == right_username
    ):
        return True
    return False


def find_matching_channel_for_update(
    db: Session,
    *,
    target_chat_id: int | None,
    target_link: str | None,
    target_username: str | None = None,
) -> PaymentChannel | None:
    target = canonical_channel_identity(
        chat_id=target_chat_id,
        username=target_username,
        link=target_link,
    )
    if target[0] is None and target[1] is None:
        return None
    for row in list_payment_channels(db):
        if identities_match(channel_canonical_identity(row), target):
            return get_payment_channel(db, int(row.id), for_update=True)
    return None


def collect_channel_protected_references(
    db: Session,
    channel: PaymentChannel,
) -> list[str]:
    blockers: list[str] = []

    identity = channel_canonical_identity(channel)
    bound_packages: list[int] = []
    for package in db.scalars(
        select(VipPackage).order_by(VipPackage.id)
    ).all():
        if identities_match(
            package_canonical_identity(package), identity
        ):
            bound_packages.append(int(package.id))

    if bound_packages:
        blockers.append(
            "terikat pada paket VIP: "
            + ", ".join(f"#{value}" for value in bound_packages)
        )

    target_chat_id, _ = identity
    if target_chat_id is not None:
        chat_actions = int(
            db.scalar(
                select(func.count())
                .select_from(TelegramAction)
                .where(
                    TelegramAction.chat_id == target_chat_id,
                    TelegramAction.status.in_(
                        NON_TERMINAL_ACTION_STATUSES
                    ),
                )
            )
            or 0
        )
        if chat_actions > 0:
            blockers.append(
                f"{chat_actions} Telegram action planned/processing "
                f"pada chat_id {target_chat_id}"
            )

    return blockers


def collect_channel_scoped_package_bindings(
    db: Session,
    channel: PaymentChannel,
) -> list[int]:
    identity = channel_canonical_identity(channel)
    bound: list[int] = []
    for package in db.scalars(
        select(VipPackage).order_by(VipPackage.id)
    ).all():
        if identities_match(
            package_canonical_identity(package), identity
        ):
            bound.append(int(package.id))
    return bound


def create_payment_channel(
    *,
    db: Session,
    owner: AdminUser,
    payload: PaymentChannelCreate,
) -> PaymentChannel:
    row = PaymentChannel(
        name=payload.name,
        purpose=PaymentChannelPurpose(
            payload.purpose
        ),
        access_type=(
            TelegramChannelAccessType(
                payload.access_type
            )
        ),
        chat_id=payload.chat_id,
        username=normalize_channel_username(payload.username),
        link=normalize_channel_link(payload.link),
        status=(
            PaymentChannelStatus.UNKNOWN
        ),
        last_checked_at=None,
    )

    try:
        db.add(row)
        db.flush()

        db.add(
            AuditLog(
                admin_user_id=owner.id,
                action=(
                    "payment.channel.create"
                ),
                resource_type=(
                    "payment_channel"
                ),
                resource_id=str(row.id),
                description=(
                    "Payment channel registry dibuat: "
                    f"{_audit_label(row)}."
                ),
                details={
                    "changed_fields": [
                        "name",
                        "purpose",
                        "access_type",
                        "chat_id",
                        "username",
                        "link",
                    ],
                    "reason":
                        payload.reason,
                    "telegram_api_called":
                        False,
                },
            )
        )

        db.commit()
        db.refresh(row)

        return row

    except Exception:
        db.rollback()
        raise


def update_payment_channel(
    *,
    db: Session,
    owner: AdminUser,
    channel: PaymentChannel,
    payload: PaymentChannelUpdate,
) -> tuple[
    PaymentChannel,
    list[str],
]:
    normalized_username = normalize_channel_username(payload.username)
    normalized_link = normalize_channel_link(payload.link)
    values = {
        "name":
            payload.name,
        "purpose":
            PaymentChannelPurpose(
                payload.purpose
            ),
        "access_type":
            TelegramChannelAccessType(
                payload.access_type
            ),
        "chat_id":
            payload.chat_id,
        "username":
            normalized_username,
        "link":
            normalized_link,
    }

    changed_fields: list[str] = []
    pending_values: dict[str, object] = {}

    for field_name, new_value in (
        values.items()
    ):
        current_value = getattr(
            channel,
            field_name,
        )

        if field_name == "username":
            values_equal = (
                normalize_username_for_compare(
                    current_value
                )
                == normalize_username_for_compare(
                    new_value  # type: ignore[arg-type]
                )
            )
        elif field_name == "link":
            values_equal = (
                normalize_channel_link(current_value)  # type: ignore[arg-type]
                == normalize_channel_link(new_value)  # type: ignore[arg-type]
            )
        else:
            values_equal = (
                current_value
                == new_value
            )

        if not values_equal:
            pending_values[field_name] = new_value
            changed_fields.append(
                field_name
            )

    if not changed_fields:
        return channel, []

    identity_fields = {"access_type", "chat_id", "username", "link"}
    identity_changed = bool(identity_fields.intersection(changed_fields))

    if identity_changed:
        locked = get_payment_channel(
            db, int(channel.id), for_update=True
        )
        channel = locked

        if channel_is_retired(channel):
            raise PaymentChannelConflictError(
                "Channel inactive tidak dapat diubah identitasnya. "
                "Reactivate/reverify via lifecycle terlebih dahulu.",
                blockers=["channel inactive"],
            )

        proposed_chat_id = pending_values.get("chat_id", channel.chat_id)
        proposed_username = pending_values.get("username", channel.username)
        proposed_link = pending_values.get("link", channel.link)
        proposed_access = pending_values.get(
            "access_type", channel.access_type
        )
        current_identity = channel_canonical_identity(channel)
        proposed_identity = canonical_channel_identity(
            chat_id=proposed_chat_id,  # type: ignore[arg-type]
            username=proposed_username,  # type: ignore[arg-type]
            link=proposed_link,  # type: ignore[arg-type]
        )
        if proposed_identity != current_identity:
            blockers = collect_channel_protected_references(db, channel)
            if blockers:
                raise PaymentChannelConflictError(
                    "Identitas Telegram channel tidak dapat diubah: "
                    + "; ".join(blockers)
                    + ".",
                    blockers=blockers,
                )
            if (
                proposed_chat_id is None
                and normalize_username_for_compare(  # type: ignore[arg-type]
                    proposed_username
                )
                is None
                and not (proposed_link or "").strip()  # type: ignore[union-attr]
            ):
                raise PaymentChannelConflictError(
                    "Identitas Telegram pengganti tidak valid: "
                    "minimal satu identifier wajib tersedia.",
                    blockers=["identitas pengganti kosong"],
                )
            _ = proposed_access

    for field_name, new_value in pending_values.items():
        setattr(channel, field_name, new_value)

    identifier_fields = {
        "access_type",
        "chat_id",
        "username",
        "link",
    }

    verification_reset = bool(
        identifier_fields.intersection(
            changed_fields
        )
    )

    if verification_reset:
        channel.status = (
            PaymentChannelStatus.UNKNOWN
        )

        channel.last_checked_at = None

    try:
        db.add(
            AuditLog(
                admin_user_id=owner.id,
                action=(
                    "payment.channel.update"
                ),
                resource_type=(
                    "payment_channel"
                ),
                resource_id=str(
                    channel.id
                ),
                description=(
                    "Payment channel registry diperbarui: "
                    f"{_audit_label(channel)}."
                ),
                details={
                    "changed_fields":
                        changed_fields,
                    "reason":
                        payload.reason,
                    "verification_reset":
                        verification_reset,
                    "telegram_api_called":
                        False,
                },
            )
        )

        db.commit()
        db.refresh(channel)

        return (
            channel,
            changed_fields,
        )

    except Exception:
        db.rollback()
        raise


def set_channel_retired(
    *,
    db: Session,
    owner: AdminUser,
    channel: PaymentChannel,
    payload: PaymentChannelLifecycleUpdate,
) -> tuple[PaymentChannel, bool]:
    locked = get_payment_channel(db, int(channel.id), for_update=True)
    channel = locked
    desired_retired = bool(payload.retired)
    currently_retired = channel_is_retired(channel)
    if desired_retired == currently_retired:
        return channel, False

    if desired_retired:
        blockers = collect_channel_protected_references(db, channel)
        if blockers:
            raise PaymentChannelConflictError(
                "Channel tidak dapat di-retire: masih terikat referensi aktif. "
                + "; ".join(blockers)
                + ".",
                blockers=blockers,
            )
        desired_status = PaymentChannelStatus.INACTIVE
    else:
        desired_status = PaymentChannelStatus.UNKNOWN

    channel.status = desired_status
    channel.last_checked_at = None
    action = (
        "payment.channel.retire"
        if desired_retired
        else "payment.channel.reactivate"
    )

    try:
        db.add(
            AuditLog(
                admin_user_id=owner.id,
                action=action,
                resource_type="payment_channel",
                resource_id=str(channel.id),
                description=(
                    "Payment channel registry "
                    f"{'di-retire' if desired_retired else 'diaktifkan kembali'}: "
                    f"{_audit_label(channel)}."
                ),
                details={
                    "retired": desired_retired,
                    "status": desired_status.value,
                    "reason": payload.reason.strip(),
                    "telegram_api_called": False,
                },
            )
        )
        db.commit()
        db.refresh(channel)
        return channel, True
    except Exception:
        db.rollback()
        raise


def delete_payment_channel(
    *,
    db: Session,
    owner: AdminUser,
    channel: PaymentChannel,
    payload: PaymentChannelDeleteRequest,
) -> int:
    raise PaymentChannelHardDeleteDisabledError()
