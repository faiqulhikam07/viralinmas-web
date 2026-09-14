"""B09C — Broadcast delivery parity tests.

Scope:

- TEXT within the Telegram message limit sends normally;
- TEXT at / just over the boundary is split deterministically
  and NEVER silently truncated;
- PHOTO/VIDEO with a short caption sends media + caption in a
  single call;
- PHOTO/VIDEO with an oversized caption sends media WITHOUT an
  invalid caption and delivers the intended text separately;
- empty/optional captions remain valid;
- ordering of media then follow-up text is preserved;
- Telegram failure during follow-up text is represented honestly
  (partial delivery, never full success);
- the existing 429 retry behaviour still works;
- recipient counters/status stay coherent after partial delivery.

The Telegram client used here is the REAL project client
abstraction (``app.services.telegram_api_client.TelegramApiClient``)
with only its HTTP layer patched at ``_request``. That keeps the
payload construction (``parse_mode``, caption presence, method
name) under test instead of mocking away the behaviour.
"""

import os
import re

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault(
    "DATABASE_URL",
    "sqlite+pysqlite:///:memory:",
)

from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import (
    BotBlocklist,
    BroadcastJob,
    BroadcastJobRecipient,
)
from app.services import (
    broadcast_worker_service,
)
from app.services.broadcast_sender_service import (
    BroadcastPartialDeliveryError,
    BroadcastSnapshotInvalidError,
    send_broadcast_snapshot,
)
from app.services.broadcast_worker_service import (
    process_broadcast_recipient,
    refresh_broadcast_job_counters,
)
from app.services.telegram_api_client import (
    TelegramApiClient,
    TelegramApiError,
)
from app.services.telegram_limits import (
    TELEGRAM_CAPTION_CHAR_LIMIT,
    TELEGRAM_MESSAGE_CHAR_LIMIT,
    TelegramHtmlValidationError,
    split_telegram_html_text,
    validate_telegram_html,
)


# ---------------------------------------------------------
# Real client + recorded HTTP layer
# ---------------------------------------------------------


class RecordingTelegramApiClient(
    TelegramApiClient
):
    """Real client whose HTTP layer is recorded.

    ``_request`` is the ONLY thing replaced, so payload
    shape, ``parse_mode``, caption presence, and method
    names are all exercised for real.
    """

    def __init__(
        self,
        *,
        fail_on_call: int | None = None,
        fail_error: Exception | None = None,
    ):
        super().__init__(
            token="test-token"
        )

        self.calls: list[
            tuple[str, dict]
        ] = []

        self._fail_on_call = fail_on_call
        self._fail_error = fail_error

        self._next_message_id = 1000

    def _request(
        self,
        method_name: str,
        *,
        payload=None,
    ):
        self.calls.append(
            (
                method_name,
                dict(payload or {}),
            )
        )

        if (
            self._fail_on_call
            is not None
            and len(self.calls)
            == self._fail_on_call
        ):
            raise (
                self._fail_error
                or TelegramApiError(
                    "Telegram call gagal",
                    error_code=400,
                )
            )

        self._next_message_id += 1

        return {
            "message_id": (
                self._next_message_id
            ),
        }


def enable_live(monkeypatch):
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


def sent_texts(client):
    return [
        payload["text"]
        for method, payload in client.calls
        if method == "sendMessage"
    ]


# ---------------------------------------------------------
# TEXT delivery
# ---------------------------------------------------------


def test_short_text_sends_normally(
    monkeypatch,
):
    enable_live(monkeypatch)

    client = RecordingTelegramApiClient()

    result = send_broadcast_snapshot(
        client=client,
        user_id=111,
        media_type="text",
        file_id=None,
        caption="<b>Halo</b> singkat",
        button_text="Buka",
        button_url="https://example.com",
    )

    assert result.success is True
    assert result.fully_delivered is True
    assert result.part_count == 1
    assert result.completed_part_count == 1

    assert len(client.calls) == 1
    method, payload = client.calls[0]

    assert method == "sendMessage"
    assert payload["text"] == "<b>Halo</b> singkat"
    assert payload["parse_mode"] == "HTML"
    assert "reply_markup" in payload


def test_exact_boundary_text_is_single_send(
    monkeypatch,
):
    enable_live(monkeypatch)

    text = "a" * (
        TELEGRAM_MESSAGE_CHAR_LIMIT
    )

    client = RecordingTelegramApiClient()

    result = send_broadcast_snapshot(
        client=client,
        user_id=111,
        media_type="text",
        file_id=None,
        caption=text,
        button_text=None,
        button_url=None,
    )

    assert result.success is True
    assert result.part_count == 1
    assert len(client.calls) == 1
    assert client.calls[0][1]["text"] == text


def test_near_boundary_text_splits_into_two(
    monkeypatch,
):
    enable_live(monkeypatch)

    text = "a" * (
        TELEGRAM_MESSAGE_CHAR_LIMIT + 1
    )

    client = RecordingTelegramApiClient()

    result = send_broadcast_snapshot(
        client=client,
        user_id=111,
        media_type="text",
        file_id=None,
        caption=text,
        button_text=None,
        button_url=None,
    )

    assert result.success is True
    assert result.part_count == 2
    assert result.completed_part_count == 2

    texts = sent_texts(client)

    assert len(texts) == 2

    # Tidak ada truncation: total karakter utuh.
    assert (
        sum(len(part) for part in texts)
        == len(text)
    )

    assert "".join(texts) == text

    # Setiap bagian menghormati batas Telegram.
    for part in texts:
        assert (
            len(part)
            <= TELEGRAM_MESSAGE_CHAR_LIMIT
        )


def test_oversized_text_preserves_full_content(
    monkeypatch,
):
    enable_live(monkeypatch)

    lines = [
        f"Baris {index} "
        + ("x" * 60)
        for index in range(400)
    ]

    text = "\n".join(lines)

    assert (
        len(text)
        > TELEGRAM_MESSAGE_CHAR_LIMIT * 2
    )

    client = RecordingTelegramApiClient()

    result = send_broadcast_snapshot(
        client=client,
        user_id=111,
        media_type="text",
        file_id=None,
        caption=text,
        button_text=None,
        button_url=None,
    )

    assert result.success is True
    assert result.part_count >= 3

    texts = sent_texts(client)

    # NO SILENT TRUNCATION: isi lengkap tetap ada.
    assert "".join(texts) == text

    # Ordering terjaga.
    assert texts[0] == text[: len(texts[0])]

    for part in texts:
        assert (
            0
            < len(part)
            <= TELEGRAM_MESSAGE_CHAR_LIMIT
        )

    # Button hanya sekali, di bagian terakhir.
    markup_calls = [
        payload
        for _, payload in client.calls
        if "reply_markup" in payload
    ]

    assert markup_calls == []


def test_oversized_text_button_only_on_last_part(
    monkeypatch,
):
    enable_live(monkeypatch)

    text = "b" * (
        TELEGRAM_MESSAGE_CHAR_LIMIT + 10
    )

    client = RecordingTelegramApiClient()

    send_broadcast_snapshot(
        client=client,
        user_id=111,
        media_type="text",
        file_id=None,
        caption=text,
        button_text="Buka",
        button_url="https://example.com",
    )

    with_markup = [
        payload
        for _, payload in client.calls
        if "reply_markup" in payload
    ]

    assert len(with_markup) == 1

    # Hanya bagian terakhir yang membawa button.
    assert client.calls[-1][1].get(
        "reply_markup"
    ) is not None

    assert client.calls[0][1].get(
        "reply_markup"
    ) is None


def test_html_tags_never_split_midway(
    monkeypatch,
):
    enable_live(monkeypatch)

    # Teks panjang dengan satu tag HTML yang
    # pasti melewati batas bagian.
    inner = "z" * (
        TELEGRAM_MESSAGE_CHAR_LIMIT + 500
    )

    text = f"<b>{inner}</b>"

    client = RecordingTelegramApiClient()

    result = send_broadcast_snapshot(
        client=client,
        user_id=111,
        media_type="text",
        file_id=None,
        caption=text,
        button_text=None,
        button_url=None,
    )

    assert result.success is True

    texts = sent_texts(client)

    assert len(texts) >= 2

    for part in texts:
        # Tag tidak pernah terpotong di tengah:
        # jumlah "<" dan ">" harus imbang.
        assert part.count("<") == part.count(
            ">"
        )

        # Setiap bagian HTML valid (tag pembuka
        # selalu ditutup di bagian yang sama).
        assert part.endswith("</b>") or (
            "<b>" in part
        )

    # Isi asli tetap utuh (tanpa kehilangan karakter).
    joined = "".join(texts)

    for chunk in (
        joined.split("<b>")[1].split(
            "</b>"
        )[0]
    ):
        assert chunk == "z"

    assert (
        joined.count("z")
        == len(inner)
    )


# ---------------------------------------------------------
# MEDIA + caption delivery
# ---------------------------------------------------------


def test_photo_short_caption_single_call(
    monkeypatch,
):
    enable_live(monkeypatch)

    client = RecordingTelegramApiClient()

    result = send_broadcast_snapshot(
        client=client,
        user_id=222,
        media_type="photo",
        file_id="photo-file",
        caption="Caption pendek",
        button_text=None,
        button_url=None,
    )

    assert result.success is True
    assert result.part_count == 1
    assert result.follow_up_required is False

    assert len(client.calls) == 1
    method, payload = client.calls[0]

    assert method == "sendPhoto"
    assert payload["photo"] == "photo-file"
    assert payload["caption"] == "Caption pendek"
    assert payload["parse_mode"] == "HTML"


def test_photo_exact_caption_boundary_single_call(
    monkeypatch,
):
    enable_live(monkeypatch)

    caption = "c" * (
        TELEGRAM_CAPTION_CHAR_LIMIT
    )

    client = RecordingTelegramApiClient()

    result = send_broadcast_snapshot(
        client=client,
        user_id=222,
        media_type="photo",
        file_id="photo-file",
        caption=caption,
        button_text=None,
        button_url=None,
    )

    assert result.success is True
    assert result.part_count == 1
    assert len(client.calls) == 1
    assert (
        client.calls[0][1]["caption"]
        == caption
    )


def test_photo_oversized_caption_sends_media_then_text(
    monkeypatch,
):
    enable_live(monkeypatch)

    caption = "d" * (
        TELEGRAM_CAPTION_CHAR_LIMIT + 50
    )

    client = RecordingTelegramApiClient()

    result = send_broadcast_snapshot(
        client=client,
        user_id=222,
        media_type="photo",
        file_id="photo-file",
        caption=caption,
        button_text="Buka",
        button_url="https://example.com",
    )

    assert result.success is True
    assert result.follow_up_required is False
    assert result.part_count == 2
    assert result.completed_part_count == 2

    # Ordering: media DULU, lalu teks.
    assert client.calls[0][0] == "sendPhoto"
    assert client.calls[1][0] == "sendMessage"

    # Media TIDAK boleh membawa caption oversized.
    media_payload = client.calls[0][1]

    assert "caption" not in media_payload

    # Tidak ada caption invalid yang dikirim.
    assert (
        media_payload.get("caption")
        is None
    )

    # Teks dikirim penuh lewat jalur teks.
    text_payload = client.calls[1][1]

    assert text_payload["text"] == caption
    assert text_payload["parse_mode"] == "HTML"

    # Button ikut di pesan teks terakhir.
    assert (
        text_payload.get("reply_markup")
        is not None
    )


def test_photo_oversized_caption_no_truncation(
    monkeypatch,
):
    enable_live(monkeypatch)

    caption = "e" * (
        TELEGRAM_CAPTION_CHAR_LIMIT + 3000
    )

    client = RecordingTelegramApiClient()

    result = send_broadcast_snapshot(
        client=client,
        user_id=222,
        media_type="photo",
        file_id="photo-file",
        caption=caption,
        button_text=None,
        button_url=None,
    )

    assert result.success is True

    texts = sent_texts(client)

    assert "".join(texts) == caption

    for part in texts:
        assert (
            len(part)
            <= TELEGRAM_MESSAGE_CHAR_LIMIT
        )

    # Media tanpa caption.
    assert "caption" not in (
        client.calls[0][1]
    )


def test_video_short_caption_single_call(
    monkeypatch,
):
    enable_live(monkeypatch)

    client = RecordingTelegramApiClient()

    result = send_broadcast_snapshot(
        client=client,
        user_id=333,
        media_type="video",
        file_id="video-file",
        caption="Caption video",
        button_text=None,
        button_url=None,
    )

    assert result.success is True
    assert result.part_count == 1

    assert len(client.calls) == 1
    method, payload = client.calls[0]

    assert method == "sendVideo"
    assert payload["video"] == "video-file"
    assert payload["caption"] == "Caption video"
    assert payload["parse_mode"] == "HTML"


def test_video_oversized_caption_sends_media_then_text(
    monkeypatch,
):
    enable_live(monkeypatch)

    caption = "f" * (
        TELEGRAM_CAPTION_CHAR_LIMIT + 1
    )

    client = RecordingTelegramApiClient()

    result = send_broadcast_snapshot(
        client=client,
        user_id=333,
        media_type="video",
        file_id="video-file",
        caption=caption,
        button_text=None,
        button_url=None,
    )

    assert result.success is True
    assert result.part_count == 2

    assert client.calls[0][0] == "sendVideo"
    assert (
        "caption" not in client.calls[0][1]
    )
    assert client.calls[1][0] == "sendMessage"
    assert (
        client.calls[1][1]["text"]
        == caption
    )


def test_empty_caption_media_is_valid(
    monkeypatch,
):
    enable_live(monkeypatch)

    client = RecordingTelegramApiClient()

    result = send_broadcast_snapshot(
        client=client,
        user_id=222,
        media_type="photo",
        file_id="photo-file",
        caption="",
        button_text=None,
        button_url=None,
    )

    assert result.success is True
    assert result.part_count == 1

    # Caption kosong tetap payload valid.
    assert client.calls[0][1]["caption"] == ""


def test_whitespace_caption_media_is_valid(
    monkeypatch,
):
    enable_live(monkeypatch)

    client = RecordingTelegramApiClient()

    result = send_broadcast_snapshot(
        client=client,
        user_id=222,
        media_type="video",
        file_id="video-file",
        caption="   ",
        button_text=None,
        button_url=None,
    )

    assert result.success is True
    assert result.part_count == 1

    assert (
        client.calls[0][1]["caption"]
        == "   "
    )


def test_empty_text_caption_is_rejected(
    monkeypatch,
):
    enable_live(monkeypatch)

    client = RecordingTelegramApiClient()

    with pytest.raises(
        BroadcastSnapshotInvalidError
    ):
        send_broadcast_snapshot(
            client=client,
            user_id=111,
            media_type="text",
            file_id=None,
            caption="   ",
            button_text=None,
            button_url=None,
        )

    assert client.calls == []


def test_photo_requires_file_id(
    monkeypatch,
):
    enable_live(monkeypatch)

    client = RecordingTelegramApiClient()

    with pytest.raises(
        BroadcastSnapshotInvalidError
    ):
        send_broadcast_snapshot(
            client=client,
            user_id=222,
            media_type="photo",
            file_id=None,
            caption="Caption",
            button_text=None,
            button_url=None,
        )

    assert client.calls == []


def test_snapshot_too_many_parts_is_rejected_before_telegram(
    monkeypatch,
):
    enable_live(monkeypatch)

    # > 10 bagian teks: template salah, harus
    # ditolak SEBELUM Telegram dipanggil.
    caption = "g" * (
        TELEGRAM_MESSAGE_CHAR_LIMIT * 12
    )

    client = RecordingTelegramApiClient()

    with pytest.raises(
        BroadcastSnapshotInvalidError
    ):
        send_broadcast_snapshot(
            client=client,
            user_id=111,
            media_type="text",
            file_id=None,
            caption=caption,
            button_text=None,
            button_url=None,
        )

    assert client.calls == []


# ---------------------------------------------------------
# Failure / retry / accounting
# ---------------------------------------------------------


def test_failure_during_follow_up_text_is_honest(
    monkeypatch,
):
    enable_live(monkeypatch)

    caption = "h" * (
        TELEGRAM_CAPTION_CHAR_LIMIT + 10
    )

    # Call 1 = media (sukses), call 2 = follow-up teks
    # (gagal). Media sudah terkirim, jadi hasilnya harus
    # parsial, BUKAN sukses penuh.
    client = RecordingTelegramApiClient(
        fail_on_call=2,
        fail_error=TelegramApiError(
            "bad request",
            error_code=400,
        ),
    )

    with pytest.raises(
        BroadcastPartialDeliveryError
    ) as exc_info:
        send_broadcast_snapshot(
            client=client,
            user_id=222,
            media_type="photo",
            file_id="photo-file",
            caption=caption,
            button_text=None,
            button_url=None,
        )

    # Jejak sebagian jujur: 1 dari 2 bagian terkirim.
    assert exc_info.value.completed_parts == 1
    assert exc_info.value.total_parts == 2

    # Media terkirim, follow-up tidak pernah sukses.
    assert len(client.calls) == 2
    assert client.calls[0][0] == "sendPhoto"
    assert client.calls[1][0] == "sendMessage"


def test_retry_429_still_works_for_text(
    monkeypatch,
):
    enable_live(monkeypatch)

    sleeps = []

    monkeypatch.setattr(
        broadcast_worker_service.time,
        "sleep",
        lambda seconds: sleeps.append(
            seconds
        ),
    )

    client = RecordingTelegramApiClient(
        fail_on_call=1,
        fail_error=TelegramApiError(
            "rate limit",
            error_code=429,
            retry_after=3,
        ),
    )

    result = broadcast_worker_service.send_with_retry(
        send_once=lambda: (
            send_broadcast_snapshot(
                client=client,
                user_id=111,
                media_type="text",
                file_id=None,
                caption="Halo",
                button_text=None,
                button_url=None,
            )
        ),
        max_attempts=3,
        retry_base_seconds=2,
    )

    assert result.success is True
    assert len(client.calls) == 2
    assert sleeps == [3]


def test_retry_429_on_later_part_does_not_resend_whole_snapshot(
    monkeypatch,
):
    """429 pada bagian KEDUA tidak boleh memicu resend.

    Retry seluruh snapshot akan menduplikasi bagian
    pertama yang sudah diterima recipient.
    """
    enable_live(monkeypatch)

    sleeps = []

    monkeypatch.setattr(
        broadcast_worker_service.time,
        "sleep",
        lambda seconds: sleeps.append(
            seconds
        ),
    )

    text = "m" * (
        TELEGRAM_MESSAGE_CHAR_LIMIT + 10
    )

    # Call 1 (bagian 1) sukses, call 2 (bagian 2) kena
    # 429. Worker TIDAK boleh mengirim ulang.
    client = RecordingTelegramApiClient(
        fail_on_call=2,
        fail_error=TelegramApiError(
            "rate limit",
            error_code=429,
            retry_after=3,
        ),
    )

    with pytest.raises(
        BroadcastPartialDeliveryError
    ):
        broadcast_worker_service.send_with_retry(
            send_once=lambda: (
                send_broadcast_snapshot(
                    client=client,
                    user_id=111,
                    media_type="text",
                    file_id=None,
                    caption=text,
                    button_text=None,
                    button_url=None,
                )
            ),
            max_attempts=3,
            retry_base_seconds=2,
        )

    # Hanya dua panggilan: bagian 1 sukses, bagian 2
    # gagal. TIDAK ada pengiriman ulang seluruh snapshot.
    assert len(client.calls) == 2
    assert sleeps == []


def make_db():
    engine = create_engine(
        "sqlite:///:memory:"
    )

    BroadcastJob.__table__.create(engine)
    BroadcastJobRecipient.__table__.create(
        engine
    )
    BotBlocklist.__table__.create(engine)

    return Session(engine)


def make_job(
    *,
    job_id=1,
    media_type="photo",
    caption="Caption",
    file_id="photo-file",
):
    return BroadcastJob(
        id=job_id,
        idempotency_key=(
            f"broadcast-job-{job_id}"
        ),
        template_id=1,
        audience="all_users",
        status="processing",
        template_name="Test",
        media_type=media_type,
        file_id=file_id,
        caption=caption,
        button_text=None,
        button_url=None,
        target_count=1,
        sent_count=0,
        failed_count=0,
        skipped_count=0,
        created_by=1,
        reason="test delivery parity",
        execution_requested_by=1,
        execution_requested_at=(
            datetime.now(timezone.utc)
        ),
        started_at=datetime.now(
            timezone.utc
        ),
    )


def make_recipient(
    *,
    recipient_id=1,
    job_id=1,
    user_id=222,
    status="sending",
):
    return BroadcastJobRecipient(
        id=recipient_id,
        job_id=job_id,
        user_id=user_id,
        status=status,
    )


def test_partial_delivery_marks_recipient_failed_not_sent(
    monkeypatch,
):
    enable_live(monkeypatch)

    db = make_db()

    job = make_job(
        media_type="photo",
        caption=(
            "i"
            * (
                TELEGRAM_CAPTION_CHAR_LIMIT
                + 5
            )
        ),
    )

    recipient = make_recipient()

    db.add_all([job, recipient])
    db.commit()

    client = RecordingTelegramApiClient(
        fail_on_call=2,
    )

    processed = process_broadcast_recipient(
        db=db,
        client=client,
        job=job,
        recipient=recipient,
        max_attempts=1,
        retry_base_seconds=0,
    )

    assert processed is False

    # Media benar-benar terkirim, tapi recipient TIDAK
    # boleh ditandai sent karena teks lanjutan gagal.
    assert recipient.status == "failed"

    assert (
        "PARTIAL_DELIVERY"
        in recipient.last_error
    )

    assert recipient.sent_at is not None

    refresh_broadcast_job_counters(
        db,
        job=job,
    )

    db.commit()

    assert job.sent_count == 0
    assert job.failed_count == 1
    assert job.status == "failed"

    db.close()


def test_multipart_success_marks_recipient_sent(
    monkeypatch,
):
    enable_live(monkeypatch)

    db = make_db()

    job = make_job(
        media_type="photo",
        caption=(
            "j"
            * (
                TELEGRAM_CAPTION_CHAR_LIMIT
                + 5
            )
        ),
    )

    recipient = make_recipient()

    db.add_all([job, recipient])
    db.commit()

    client = RecordingTelegramApiClient()

    processed = process_broadcast_recipient(
        db=db,
        client=client,
        job=job,
        recipient=recipient,
        max_attempts=1,
        retry_base_seconds=0,
    )

    assert processed is True
    assert recipient.status == "sent"
    assert recipient.sent_at is not None

    # Sukses penuh tidak meninggalkan error/last_error.
    assert recipient.last_error is None

    refresh_broadcast_job_counters(
        db,
        job=job,
    )

    db.commit()

    assert job.sent_count == 1
    assert job.failed_count == 0
    assert job.status == "completed"

    db.close()


def test_one_recipient_partial_does_not_corrupt_counters(
    monkeypatch,
):
    enable_live(monkeypatch)

    db = make_db()

    job = make_job(
        media_type="photo",
        caption=(
            "k"
            * (
                TELEGRAM_CAPTION_CHAR_LIMIT
                + 5
            )
        ),
    )

    job.target_count = 2

    ok_recipient = make_recipient(
        recipient_id=1,
        user_id=222,
        status="sending",
    )

    bad_recipient = make_recipient(
        recipient_id=2,
        user_id=333,
        status="sending",
    )

    db.add_all(
        [job, ok_recipient, bad_recipient]
    )
    db.commit()

    good_client = RecordingTelegramApiClient()

    assert (
        process_broadcast_recipient(
            db=db,
            client=good_client,
            job=job,
            recipient=ok_recipient,
            max_attempts=1,
            retry_base_seconds=0,
        )
        is True
    )

    bad_client = RecordingTelegramApiClient(
        fail_on_call=2,
    )

    assert (
        process_broadcast_recipient(
            db=db,
            client=bad_client,
            job=job,
            recipient=bad_recipient,
            max_attempts=1,
            retry_base_seconds=0,
        )
        is False
    )

    refresh_broadcast_job_counters(
        db,
        job=job,
    )

    db.commit()

    # Counter koheren: satu sukses, satu gagal parsial.
    assert job.sent_count == 1
    assert job.failed_count == 1
    assert job.skipped_count == 0
    assert job.status == "failed"

    assert ok_recipient.status == "sent"
    assert bad_recipient.status == "failed"

    db.close()


# ---------------------------------------------------------
# Splitter unit guarantees
# ---------------------------------------------------------


def test_splitter_never_truncates_plain_text():
    text = "q" * 10000

    parts = split_telegram_html_text(text)

    assert "".join(parts) == text

    for part in parts:
        assert (
            0
            < len(part)
            <= TELEGRAM_MESSAGE_CHAR_LIMIT
        )


def test_splitter_preserves_existing_tags():
    text = "<i>halo</i>"

    parts = split_telegram_html_text(text)

    assert parts == [text]


def test_splitter_limits_must_be_positive():
    with pytest.raises(ValueError):
        split_telegram_html_text(
            "halo",
            limit=0,
        )


# ---------------------------------------------------------
# B09C corrective #1 — HTML-safe splitting
# ---------------------------------------------------------


_TAG_FOR_STRIP = re.compile(
    r"<[A-Za-z/][^>]*>"
)


def strip_tags(value: str) -> str:
    """Normalisasi: buang HANYA markup, sisakan entity."""
    return _TAG_FOR_STRIP.sub("", value)


def logical_content(parts):
    """Content logis lengkap dari bagian-bagian gabungan."""
    return strip_tags("".join(parts))


def test_splitter_keeps_named_entity_atomic():
    inner = "a" * (
        TELEGRAM_MESSAGE_CHAR_LIMIT - 2
    )

    text = inner + "&amp;" + "b" * 20

    parts = split_telegram_html_text(text)

    assert len(parts) >= 2

    for part in parts:
        # Entity tidak pernah terbelah: tidak ada "&"
        # telanjang yang tidak diikuti ";" yang valid.
        assert "&amp;" in part or "&" not in part

    # Entity utuh tepat satu kali.
    assert "".join(parts).count("&amp;") == 1

    assert logical_content(parts) == text

    for part in parts:
        assert (
            0
            < len(part)
            <= TELEGRAM_MESSAGE_CHAR_LIMIT
        )


def test_splitter_keeps_numeric_entity_atomic():
    inner = "a" * (
        TELEGRAM_MESSAGE_CHAR_LIMIT - 4
    )

    text = (
        inner + "&#128512;" + "b" * 30
    )

    parts = split_telegram_html_text(text)

    assert len(parts) >= 2

    assert (
        "".join(parts).count("&#128512;")
        == 1
    )

    for part in parts:
        assert "&#128512;" in part or (
            "&#" not in part
        )

    assert logical_content(parts) == text


def test_splitter_reopens_anchor_with_href():
    href = "https://example.com/promo"

    inner = "x" * (
        TELEGRAM_MESSAGE_CHAR_LIMIT + 200
    )

    text = (
        f'<a href="{href}">'
        f"{inner}</a>"
    )

    parts = split_telegram_html_text(text)

    assert len(parts) >= 2

    for part in parts:
        # Setiap bagian yang membuka <a> memakai href
        # LENGKAP, tidak kehilangan atribut.
        if "<a" in part:
            assert (
                f'<a href="{href}">'
                in part
            )

        assert (
            0
            < len(part)
            <= TELEGRAM_MESSAGE_CHAR_LIMIT
        )

    assert (
        "".join(parts).count(href)
        == len(parts)
    )

    assert logical_content(parts) == inner


def test_splitter_preserves_nested_tag_order():
    inner = "y" * (
        TELEGRAM_MESSAGE_CHAR_LIMIT + 100
    )

    text = f"<b><i>{inner}</i></b>"

    parts = split_telegram_html_text(text)

    assert len(parts) >= 2

    for part in parts:
        assert (
            part.count("<b>") == 1
        )
        assert (
            part.count("<i>") == 1
        )

        # Urutan nesting benar: <b> ... <i> ... </i> ... </b>
        assert part.index("<b>") < (
            part.index("<i>")
        )
        assert part.index("<i>") < (
            part.index("</i>")
        )
        assert part.index("</i>") < (
            part.index("</b>")
        )

        assert (
            0
            < len(part)
            <= TELEGRAM_MESSAGE_CHAR_LIMIT
        )

    assert logical_content(parts) == inner


def test_splitter_supports_code_and_pre():
    inner = "c" * (
        TELEGRAM_MESSAGE_CHAR_LIMIT + 50
    )

    for tag in ("code", "pre"):
        parts = split_telegram_html_text(
            f"<{tag}>{inner}</{tag}>"
        )

        assert len(parts) >= 2

        for part in parts:
            assert part.startswith(
                f"<{tag}>"
            )
            assert part.endswith(
                f"</{tag}>"
            )
            assert (
                len(part)
                <= TELEGRAM_MESSAGE_CHAR_LIMIT
            )

        assert logical_content(parts) == inner


def test_generated_parts_are_individually_valid():
    href = "https://example.com/x"

    text = (
        f'<b><a href="{href}">'
        + "z" * (
            TELEGRAM_MESSAGE_CHAR_LIMIT * 3
        )
        + "</a></b>"
    )

    parts = split_telegram_html_text(text)

    assert len(parts) >= 3

    for part in parts:
        # Kontrak validator project: setiap bagian valid.
        validate_telegram_html(part)

        assert (
            0
            < len(part)
            <= TELEGRAM_MESSAGE_CHAR_LIMIT
        )

    assert (
        logical_content(parts)
        == "z"
        * (TELEGRAM_MESSAGE_CHAR_LIMIT * 3)
    )


def test_splitter_rejects_malformed_html():
    with pytest.raises(
        TelegramHtmlValidationError
    ):
        split_telegram_html_text(
            "<b>belum ditutup"
        )

    with pytest.raises(
        TelegramHtmlValidationError
    ):
        split_telegram_html_text(
            "<b>x</i>"
        )


def test_splitter_rejects_unsupported_html():
    with pytest.raises(
        TelegramHtmlValidationError
    ):
        split_telegram_html_text(
            "<div>halo</div>"
        )

    with pytest.raises(
        TelegramHtmlValidationError
    ):
        split_telegram_html_text(
            '<a href="x" onclick="y">z</a>'
        )


def test_oversized_caption_malformed_html_rejected_before_telegram(
    monkeypatch,
):
    enable_live(monkeypatch)

    client = RecordingTelegramApiClient()

    with pytest.raises(
        BroadcastSnapshotInvalidError
    ):
        send_broadcast_snapshot(
            client=client,
            user_id=111,
            media_type="text",
            file_id=None,
            caption="<b>"
            + "m" * 5000,
            button_text=None,
            button_url=None,
        )

    assert client.calls == []


def test_oversized_caption_unsupported_html_rejected_before_telegram(
    monkeypatch,
):
    enable_live(monkeypatch)

    client = RecordingTelegramApiClient()

    with pytest.raises(
        BroadcastSnapshotInvalidError
    ):
        send_broadcast_snapshot(
            client=client,
            user_id=111,
            media_type="text",
            file_id=None,
            caption="<div>"
            + "n" * 5000
            + "</div>",
            button_text=None,
            button_url=None,
        )

    assert client.calls == []


def test_splitter_never_silently_truncates_markup_text():
    href = "https://example.com/link"

    body = "k" * (
        TELEGRAM_MESSAGE_CHAR_LIMIT * 2
    )

    text = (
        f'<blockquote><a href="{href}">'
        f"{body}</a></blockquote>"
    )

    parts = split_telegram_html_text(text)

    # Content logis lengkap, tanpa kehilangan karakter.
    assert logical_content(parts) == body

    # Semua markup asli tetap hadir (href tidak dibuang).
    assert (
        "".join(parts).count(href)
        >= len(parts)
    )


def test_splitter_part_size_within_configured_bound():
    limit = 512

    text = (
        f'<b><a href="https://example.com">'
        + "w" * 4000
        + "</a></b>"
    )

    parts = split_telegram_html_text(
        text,
        limit=limit,
    )

    assert len(parts) >= 2

    for part in parts:
        assert len(part) <= limit

        validate_telegram_html(part)


# ---------------------------------------------------------
# B09C corrective #1 — duplicate button on oversized caption
# ---------------------------------------------------------


def test_photo_oversized_caption_has_no_duplicate_button(
    monkeypatch,
):
    enable_live(monkeypatch)

    caption = "p" * (
        TELEGRAM_CAPTION_CHAR_LIMIT + 50
    )

    client = RecordingTelegramApiClient()

    send_broadcast_snapshot(
        client=client,
        user_id=222,
        media_type="photo",
        file_id="photo-file",
        caption=caption,
        button_text="Buka",
        button_url="https://example.com",
    )

    # Media TIDAK membawa tombol.
    assert (
        client.calls[0][1].get(
            "reply_markup"
        )
        is None
    )

    # Hanya bagian teks TERAKHIR yang membawa tombol.
    markup_payloads = [
        payload
        for _, payload in client.calls
        if payload.get("reply_markup")
        is not None
    ]

    assert len(markup_payloads) == 1

    assert (
        client.calls[-1][1].get(
            "reply_markup"
        )
        is not None
    )


def test_video_oversized_caption_has_no_duplicate_button(
    monkeypatch,
):
    enable_live(monkeypatch)

    caption = "v" * (
        TELEGRAM_CAPTION_CHAR_LIMIT + 1
    )

    client = RecordingTelegramApiClient()

    send_broadcast_snapshot(
        client=client,
        user_id=333,
        media_type="video",
        file_id="video-file",
        caption=caption,
        button_text="Tonton",
        button_url="https://example.com",
    )

    assert client.calls[0][0] == "sendVideo"

    assert (
        client.calls[0][1].get(
            "reply_markup"
        )
        is None
    )

    markup_payloads = [
        payload
        for _, payload in client.calls
        if payload.get("reply_markup")
        is not None
    ]

    assert len(markup_payloads) == 1

    assert (
        client.calls[-1][1].get(
            "reply_markup"
        )
        is not None
    )


def test_photo_short_caption_keeps_media_button(
    monkeypatch,
):
    enable_live(monkeypatch)

    client = RecordingTelegramApiClient()

    send_broadcast_snapshot(
        client=client,
        user_id=222,
        media_type="photo",
        file_id="photo-file",
        caption="Caption pendek",
        button_text="Buka",
        button_url="https://example.com",
    )

    assert len(client.calls) == 1

    method, payload = client.calls[0]

    assert method == "sendPhoto"
    assert (
        payload.get("reply_markup")
        is not None
    )


def test_video_short_caption_keeps_media_button(
    monkeypatch,
):
    enable_live(monkeypatch)

    client = RecordingTelegramApiClient()

    send_broadcast_snapshot(
        client=client,
        user_id=333,
        media_type="video",
        file_id="video-file",
        caption="Caption video",
        button_text="Tonton",
        button_url="https://example.com",
    )

    assert len(client.calls) == 1

    method, payload = client.calls[0]

    assert method == "sendVideo"
    assert (
        payload.get("reply_markup")
        is not None
    )
