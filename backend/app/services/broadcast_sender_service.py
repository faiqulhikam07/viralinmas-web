from dataclasses import dataclass
from typing import Any

from app.core.config import settings
from app.services.telegram_api_client import (
    TelegramApiClient,
)


class BroadcastSendError(Exception):
    pass


class BroadcastLiveExecutionDisabledError(
    BroadcastSendError
):
    pass


class BroadcastSnapshotInvalidError(
    BroadcastSendError
):
    pass


@dataclass(
    frozen=True
)
class BroadcastSendResult:
    success: bool
    user_id: int
    media_type: str
    telegram_api_called: bool
    message_id: int | None


def build_button_markup(
    *,
    button_text: str | None,
    button_url: str | None,
) -> dict[str, Any] | None:
    if (
        button_text is None
        and button_url is None
    ):
        return None

    if (
        button_text is None
        or button_url is None
    ):
        raise BroadcastSnapshotInvalidError(
            "button_text dan button_url "
            "harus tersedia berpasangan."
        )

    clean_text = button_text.strip()
    clean_url = button_url.strip()

    if not clean_text or not clean_url:
        raise BroadcastSnapshotInvalidError(
            "Button broadcast tidak valid."
        )

    return {
        "inline_keyboard": [
            [
                {
                    "text": clean_text,
                    "url": clean_url,
                }
            ]
        ]
    }


def validate_broadcast_snapshot(
    *,
    media_type: str,
    file_id: str | None,
    caption: str,
) -> None:
    if media_type not in {
        "text",
        "photo",
        "video",
    }:
        raise BroadcastSnapshotInvalidError(
            "media_type broadcast tidak didukung."
        )

    if not caption.strip():
        raise BroadcastSnapshotInvalidError(
            "Caption broadcast kosong."
        )

    if (
        media_type in {
            "photo",
            "video",
        }
        and (
            file_id is None
            or not file_id.strip()
        )
    ):
        raise BroadcastSnapshotInvalidError(
            "file_id wajib untuk media broadcast."
        )


def get_broadcast_staging_user_ids() -> set[int]:
    result: set[int] = set()

    raw = (
        settings
        .telegram_broadcast_staging_user_ids
    )

    for item in raw.split(","):
        clean = item.strip()

        if not clean:
            continue

        try:
            user_id = int(clean)

        except ValueError:
            raise BroadcastLiveExecutionDisabledError(
                "TELEGRAM_BROADCAST_STAGING_USER_IDS "
                "berisi Telegram ID tidak valid."
            )

        if user_id <= 0:
            raise BroadcastLiveExecutionDisabledError(
                "Telegram staging user_id "
                "harus lebih dari 0."
            )

        result.add(user_id)

    return result


def require_broadcast_recipient_allowed(
    *,
    user_id: int,
) -> None:
    if settings.app_env == "production":
        return

    if settings.app_env != "staging":
        raise BroadcastLiveExecutionDisabledError(
            "Broadcast live hanya diperbolehkan "
            "pada staging atau production."
        )

    allowed = (
        get_broadcast_staging_user_ids()
    )

    if not allowed:
        raise BroadcastLiveExecutionDisabledError(
            "Staging broadcast allowlist kosong."
        )

    if user_id not in allowed:
        raise BroadcastLiveExecutionDisabledError(
            "Telegram user_id tidak termasuk "
            "staging broadcast allowlist."
        )


def require_broadcast_live_gate() -> None:
    if (
        settings.telegram_live_execution
        is not True
    ):
        raise BroadcastLiveExecutionDisabledError(
            "TELEGRAM_LIVE_EXECUTION=false."
        )

    if (
        settings.telegram_broadcast_execution_enabled
        is not True
    ):
        raise BroadcastLiveExecutionDisabledError(
            "TELEGRAM_BROADCAST_EXECUTION_ENABLED=false."
        )


def send_broadcast_snapshot(
    *,
    client: TelegramApiClient,
    user_id: int,
    media_type: str,
    file_id: str | None,
    caption: str,
    button_text: str | None,
    button_url: str | None,
) -> BroadcastSendResult:
    if user_id <= 0:
        raise BroadcastSnapshotInvalidError(
            "Telegram user_id tidak valid."
        )

    validate_broadcast_snapshot(
        media_type=media_type,
        file_id=file_id,
        caption=caption,
    )

    reply_markup = build_button_markup(
        button_text=button_text,
        button_url=button_url,
    )

    require_broadcast_live_gate()

    require_broadcast_recipient_allowed(
        user_id=user_id,
    )

    if media_type == "text":
        result = client.send_message(
            chat_id=user_id,
            text=caption,
            reply_markup=reply_markup,
        )

    elif media_type == "photo":
        result = client.send_photo(
            chat_id=user_id,
            photo=file_id or "",
            caption=caption,
            reply_markup=reply_markup,
        )

    else:
        result = client.send_video(
            chat_id=user_id,
            video=file_id or "",
            caption=caption,
            reply_markup=reply_markup,
        )

    message_id = result.get(
        "message_id"
    )

    if not isinstance(
        message_id,
        int,
    ):
        message_id = None

    return BroadcastSendResult(
        success=True,
        user_id=user_id,
        media_type=media_type,
        telegram_api_called=True,
        message_id=message_id,
    )
