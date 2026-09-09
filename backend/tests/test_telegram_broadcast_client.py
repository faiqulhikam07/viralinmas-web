from app.services.telegram_api_client import (
    TelegramApiClient,
)


def make_client():
    return TelegramApiClient(
        token="test-token"
    )


def test_send_message_payload(
    monkeypatch,
):
    client = make_client()
    calls = []

    def fake_request(
        method_name,
        *,
        payload=None,
    ):
        calls.append(
            (
                method_name,
                payload,
            )
        )

        return {
            "message_id": 10,
        }

    monkeypatch.setattr(
        client,
        "_request",
        fake_request,
    )

    result = client.send_message(
        chat_id=123,
        text="<b>Hello</b>",
        reply_markup={
            "inline_keyboard": [
                [
                    {
                        "text": "Buka",
                        "url": "https://example.com",
                    }
                ]
            ]
        },
    )

    assert result["message_id"] == 10

    method, payload = calls[0]

    assert method == "sendMessage"
    assert payload["chat_id"] == 123
    assert payload["text"] == "<b>Hello</b>"
    assert payload["parse_mode"] == "HTML"
    assert "reply_markup" in payload


def test_send_photo_payload(
    monkeypatch,
):
    client = make_client()
    calls = []

    def fake_request(
        method_name,
        *,
        payload=None,
    ):
        calls.append(
            (
                method_name,
                payload,
            )
        )

        return {
            "message_id": 11,
        }

    monkeypatch.setattr(
        client,
        "_request",
        fake_request,
    )

    client.send_photo(
        chat_id=456,
        photo="photo-file-id",
        caption="Caption",
    )

    method, payload = calls[0]

    assert method == "sendPhoto"
    assert payload["photo"] == "photo-file-id"
    assert payload["caption"] == "Caption"
    assert payload["parse_mode"] == "HTML"


def test_send_video_payload(
    monkeypatch,
):
    client = make_client()
    calls = []

    def fake_request(
        method_name,
        *,
        payload=None,
    ):
        calls.append(
            (
                method_name,
                payload,
            )
        )

        return {
            "message_id": 12,
        }

    monkeypatch.setattr(
        client,
        "_request",
        fake_request,
    )

    client.send_video(
        chat_id=789,
        video="video-file-id",
        caption="Video caption",
    )

    method, payload = calls[0]

    assert method == "sendVideo"
    assert payload["video"] == "video-file-id"
    assert payload["caption"] == "Video caption"
    assert payload["parse_mode"] == "HTML"
