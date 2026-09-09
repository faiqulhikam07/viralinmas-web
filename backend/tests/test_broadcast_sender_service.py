import pytest

from app.core.config import settings
from app.services.broadcast_sender_service import (
    BroadcastLiveExecutionDisabledError,
    BroadcastSnapshotInvalidError,
    build_button_markup,
    send_broadcast_snapshot,
)


class FakeTelegramClient:
    def __init__(self):
        self.calls = []

    def send_message(
        self,
        *,
        chat_id,
        text,
        reply_markup=None,
    ):
        self.calls.append(
            (
                "text",
                chat_id,
                text,
                reply_markup,
            )
        )

        return {
            "message_id": 101,
        }

    def send_photo(
        self,
        *,
        chat_id,
        photo,
        caption,
        reply_markup=None,
    ):
        self.calls.append(
            (
                "photo",
                chat_id,
                photo,
                caption,
                reply_markup,
            )
        )

        return {
            "message_id": 102,
        }

    def send_video(
        self,
        *,
        chat_id,
        video,
        caption,
        reply_markup=None,
    ):
        self.calls.append(
            (
                "video",
                chat_id,
                video,
                caption,
                reply_markup,
            )
        )

        return {
            "message_id": 103,
        }


def enable_live(
    monkeypatch,
):
    monkeypatch.setattr(
        settings,
        "telegram_live_execution",
        True,
    )

    monkeypatch.setattr(
        settings,
        "telegram_broadcast_execution_enabled",
        True,
    )

    monkeypatch.setattr(
        settings,
        "app_env",
        "staging",
    )

    monkeypatch.setattr(
        settings,
        "telegram_broadcast_staging_user_ids",
        "111,222,333",
    )


def test_button_markup():
    result = build_button_markup(
        button_text="Buka",
        button_url="https://example.com",
    )

    assert result == {
        "inline_keyboard": [
            [
                {
                    "text": "Buka",
                    "url": "https://example.com",
                }
            ]
        ]
    }


def test_button_pair_required():
    with pytest.raises(
        BroadcastSnapshotInvalidError
    ):
        build_button_markup(
            button_text="Buka",
            button_url=None,
        )


def test_global_live_gate_blocks(
    monkeypatch,
):
    monkeypatch.setattr(
        settings,
        "telegram_live_execution",
        False,
    )

    monkeypatch.setattr(
        settings,
        "telegram_broadcast_execution_enabled",
        True,
    )

    client = FakeTelegramClient()

    with pytest.raises(
        BroadcastLiveExecutionDisabledError
    ):
        send_broadcast_snapshot(
            client=client,
            user_id=123,
            media_type="text",
            file_id=None,
            caption="Hello",
            button_text=None,
            button_url=None,
        )

    assert client.calls == []


def test_broadcast_gate_blocks(
    monkeypatch,
):
    monkeypatch.setattr(
        settings,
        "telegram_live_execution",
        True,
    )

    monkeypatch.setattr(
        settings,
        "telegram_broadcast_execution_enabled",
        False,
    )

    client = FakeTelegramClient()

    with pytest.raises(
        BroadcastLiveExecutionDisabledError
    ):
        send_broadcast_snapshot(
            client=client,
            user_id=123,
            media_type="text",
            file_id=None,
            caption="Hello",
            button_text=None,
            button_url=None,
        )

    assert client.calls == []


def test_send_text(
    monkeypatch,
):
    enable_live(
        monkeypatch
    )

    client = FakeTelegramClient()

    result = send_broadcast_snapshot(
        client=client,
        user_id=111,
        media_type="text",
        file_id=None,
        caption="<b>Hello</b>",
        button_text="Buka",
        button_url="https://example.com",
    )

    assert result.success is True
    assert result.message_id == 101
    assert result.telegram_api_called is True

    assert client.calls[0][0] == "text"
    assert client.calls[0][1] == 111


def test_send_photo(
    monkeypatch,
):
    enable_live(
        monkeypatch
    )

    client = FakeTelegramClient()

    result = send_broadcast_snapshot(
        client=client,
        user_id=222,
        media_type="photo",
        file_id="photo-file",
        caption="Photo caption",
        button_text=None,
        button_url=None,
    )

    assert result.message_id == 102
    assert client.calls[0][0] == "photo"


def test_send_video(
    monkeypatch,
):
    enable_live(
        monkeypatch
    )

    client = FakeTelegramClient()

    result = send_broadcast_snapshot(
        client=client,
        user_id=333,
        media_type="video",
        file_id="video-file",
        caption="Video caption",
        button_text=None,
        button_url=None,
    )

    assert result.message_id == 103
    assert client.calls[0][0] == "video"


def test_photo_requires_file_id(
    monkeypatch,
):
    enable_live(
        monkeypatch
    )

    client = FakeTelegramClient()

    with pytest.raises(
        BroadcastSnapshotInvalidError
    ):
        send_broadcast_snapshot(
            client=client,
            user_id=222,
            media_type="photo",
            file_id=None,
            caption="Photo caption",
            button_text=None,
            button_url=None,
        )

    assert client.calls == []


def test_invalid_media_type(
    monkeypatch,
):
    enable_live(
        monkeypatch
    )

    client = FakeTelegramClient()

    with pytest.raises(
        BroadcastSnapshotInvalidError
    ):
        send_broadcast_snapshot(
            client=client,
            user_id=222,
            media_type="document",
            file_id="file",
            caption="Caption",
            button_text=None,
            button_url=None,
        )

    assert client.calls == []


def test_staging_blocks_user_outside_allowlist(
    monkeypatch,
):
    enable_live(
        monkeypatch
    )

    client = FakeTelegramClient()

    with pytest.raises(
        BroadcastLiveExecutionDisabledError
    ):
        send_broadcast_snapshot(
            client=client,
            user_id=999,
            media_type="text",
            file_id=None,
            caption="Blocked staging message",
            button_text=None,
            button_url=None,
        )

    assert client.calls == []


def test_development_live_is_blocked(
    monkeypatch,
):
    enable_live(
        monkeypatch
    )

    monkeypatch.setattr(
        settings,
        "app_env",
        "development",
    )

    client = FakeTelegramClient()

    with pytest.raises(
        BroadcastLiveExecutionDisabledError
    ):
        send_broadcast_snapshot(
            client=client,
            user_id=111,
            media_type="text",
            file_id=None,
            caption="Should never send",
            button_text=None,
            button_url=None,
        )

    assert client.calls == []
