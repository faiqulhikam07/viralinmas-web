from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    PaymentChannel,
    PaymentChannelStatus,
    VipPackage,
)
from app.services.payment_channels_service import (
    canonical_channel_identity,
)
from app.services.telegram_api_client import (
    TelegramApiClient,
    TelegramApiError,
)


SUPPORTED_CHAT_TYPES = {
    "group",
    "supergroup",
    "channel",
}


ELIGIBILITY_REASONS = {
    "eligible": "Target memenuhi strict-green eligibility.",
    "invalid_target": "Target registry tidak memiliki identitas Telegram yang valid.",
    "unreachable": "Chat tidak dapat dijangkau oleh bot Payment.",
    "invalid_chat_id": "Telegram mengembalikan chat_id yang tidak valid.",
    "unsupported_chat_type": "Tipe chat bukan group, supergroup, atau channel.",
    "bot_not_admin": "Bot Payment bukan administrator/creator.",
    "missing_invite_permission": "Bot tidak memiliki izin mengundang user.",
    "missing_promote_permission": "Bot tidak memiliki izin menambah administrator.",
    "channel_post_forbidden": "Bot tidak memiliki izin mengirim post ke channel.",
}


def evaluate_broadcast_chat_eligibility(
    snapshot: dict[str, Any],
) -> tuple[bool, str, str]:
    """Canonical strict-green rule for discovery, planning, and worker."""
    chat_id = snapshot.get("chat_id")
    if not isinstance(chat_id, int) or chat_id == 0:
        code = "invalid_chat_id"
    elif snapshot.get("reachable") is not True:
        code = "unreachable"
    elif snapshot.get("chat_type") not in SUPPORTED_CHAT_TYPES:
        code = "unsupported_chat_type"
    elif snapshot.get("bot_is_admin") is not True:
        code = "bot_not_admin"
    elif snapshot.get("can_invite_users") is not True:
        code = "missing_invite_permission"
    elif snapshot.get("can_promote_members") is not True:
        code = "missing_promote_permission"
    elif (
        snapshot.get("chat_type") == "channel"
        and snapshot.get("bot_status") != "creator"
        and snapshot.get("can_post_messages") is not True
    ):
        code = "channel_post_forbidden"
    else:
        code = "eligible"

    return (
        code == "eligible",
        code,
        ELIGIBILITY_REASONS[code],
    )


def _candidate_key(candidate: dict[str, Any]) -> tuple[str, str]:
    chat_id = candidate.get("configured_chat_id")
    if isinstance(chat_id, int) and chat_id != 0:
        return ("chat_id", str(chat_id))
    return ("username", str(candidate.get("username") or "").lower())


def _merge_candidate(
    store: dict[tuple[str, str], dict[str, Any]],
    *,
    configured_chat_id: int | None,
    username: str | None,
    title: str,
    source: dict[str, Any],
) -> None:
    candidate = {
        "configured_chat_id": configured_chat_id,
        "username": username,
        "title": title,
        "sources": [source],
    }
    key = _candidate_key(candidate)
    if not key[1]:
        key = ("invalid", f"{source['type']}:{source['id']}")

    existing = store.get(key)
    if existing is None:
        store[key] = candidate
        return

    if source not in existing["sources"]:
        existing["sources"].append(source)


def collect_broadcast_chat_candidates(
    db: Session,
) -> list[dict[str, Any]]:
    """Read existing Web registry sources; never creates a second registry."""
    store: dict[tuple[str, str], dict[str, Any]] = {}

    channels = db.scalars(
        select(PaymentChannel)
        .where(PaymentChannel.status != PaymentChannelStatus.INACTIVE)
        .order_by(PaymentChannel.id)
    ).all()
    for row in channels:
        chat_id, username = canonical_channel_identity(
            chat_id=row.chat_id,
            username=row.username,
            link=row.link,
        )
        _merge_candidate(
            store,
            configured_chat_id=chat_id,
            username=username,
            title=row.name,
            source={"type": "payment_channel", "id": row.id},
        )

    packages = db.scalars(
        select(VipPackage).order_by(VipPackage.id)
    ).all()
    for row in packages:
        chat_id, username = canonical_channel_identity(
            chat_id=row.group_id,
            username=None,
            link=row.link,
        )
        if chat_id is None and username is None:
            continue
        _merge_candidate(
            store,
            configured_chat_id=chat_id,
            username=username,
            title=row.nama or f"VIP Package #{row.id}",
            source={"type": "vip_package", "id": row.id},
        )

    return list(store.values())


def _inspection_base(candidate: dict[str, Any]) -> dict[str, Any]:
    return {
        "chat_id": candidate.get("configured_chat_id"),
        "title": candidate.get("title") or "Chat tersimpan",
        "chat_type": "unknown",
        "username": candidate.get("username"),
        "reachable": False,
        "bot_status": "unknown",
        "bot_is_admin": False,
        "can_invite_users": False,
        "can_promote_members": False,
        "can_post_messages": False,
        "sources": list(candidate.get("sources") or []),
        "telegram_error": None,
        "verified_at": datetime.now(timezone.utc).isoformat(),
    }


def inspect_broadcast_chat_target(
    *,
    client: TelegramApiClient,
    candidate: dict[str, Any],
    bot_id: int | None = None,
) -> dict[str, Any]:
    snapshot = _inspection_base(candidate)
    target: int | str | None = candidate.get("configured_chat_id")
    if target is None and candidate.get("username"):
        target = f"@{candidate['username']}"
    if target is None:
        snapshot.update(
            eligible=False,
            reason_code="invalid_target",
            reason=ELIGIBILITY_REASONS["invalid_target"],
        )
        return snapshot

    try:
        chat = client.get_chat(chat_id=target)
        actual_chat_id = chat.get("id")
        snapshot.update(
            chat_id=actual_chat_id,
            title=chat.get("title") or snapshot["title"],
            chat_type=str(chat.get("type") or "unknown").lower(),
            username=chat.get("username") or snapshot["username"],
            reachable=True,
        )

        if bot_id is None:
            me = client.get_me()
            bot_id = me.get("id")
        if not isinstance(bot_id, int) or bot_id <= 0:
            raise TelegramApiError("Response getMe tidak memiliki bot id valid.")

        member = client.get_chat_member(
            chat_id=actual_chat_id,
            user_id=bot_id,
        )
        status = str(member.get("status") or "unknown").lower()
        creator = status == "creator"
        is_admin = status in {"administrator", "creator"}
        snapshot.update(
            bot_status=status,
            bot_is_admin=is_admin,
            can_invite_users=(creator or bool(member.get("can_invite_users"))),
            can_promote_members=(creator or bool(member.get("can_promote_members"))),
            can_post_messages=(creator or bool(member.get("can_post_messages"))),
        )
    except (TelegramApiError, TypeError, ValueError) as exc:
        snapshot["telegram_error"] = str(exc)[:200]

    eligible, reason_code, reason = evaluate_broadcast_chat_eligibility(snapshot)
    snapshot.update(
        eligible=eligible,
        reason_code=reason_code,
        reason=reason,
    )
    return snapshot


def discover_broadcast_chat_targets(
    *,
    db: Session,
    client: TelegramApiClient,
) -> list[dict[str, Any]]:
    candidates = collect_broadcast_chat_candidates(db)
    bot_id: int | None = None
    try:
        me = client.get_me()
        value = me.get("id")
        if isinstance(value, int) and value > 0:
            bot_id = value
    except TelegramApiError:
        pass

    result: list[dict[str, Any]] = []
    by_chat_id: dict[int, dict[str, Any]] = {}
    for candidate in candidates:
        item = inspect_broadcast_chat_target(
            client=client,
            candidate=candidate,
            bot_id=bot_id,
        )
        chat_id = item.get("chat_id")
        if isinstance(chat_id, int) and chat_id != 0 and chat_id in by_chat_id:
            existing = by_chat_id[chat_id]
            for source in item["sources"]:
                if source not in existing["sources"]:
                    existing["sources"].append(source)
            continue
        result.append(item)
        if isinstance(chat_id, int) and chat_id != 0:
            by_chat_id[chat_id] = item

    return sorted(
        result,
        key=lambda item: (
            not bool(item.get("eligible")),
            str(item.get("title") or "").lower(),
            int(item.get("chat_id") or 0),
        ),
    )
