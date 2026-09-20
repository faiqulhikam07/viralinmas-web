from dataclasses import dataclass
from typing import Any

from app.core.config import settings
from app.services.telegram_api_client import (
    TelegramApiClient,
)
from app.services.telegram_limits import (
    MAX_TELEGRAM_PARTS_PER_BROADCAST,
    TELEGRAM_CAPTION_CHAR_LIMIT,
    TELEGRAM_MESSAGE_CHAR_LIMIT,
    TelegramHtmlValidationError,
    build_telegram_chunks,
    caption_fits_telegram_limit,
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


class BroadcastPartialDeliveryError(
    BroadcastSendError
):
    """Sebagian snapshot sudah benar-benar terkirim.

    Media/teks awal sudah diterima recipient, lalu
    bagian berikutnya gagal. Error ini membawa jejak
    bagian yang sudah terkirim supaya worker TIDAK
    memperlakukannya sebagai kegagalan total (dan tidak
    pernah mengirim ulang otomatis, yang akan
    menduplikasi bagian awal).
    """

    def __init__(
        self,
        *,
        completed_parts: int,
        total_parts: int,
        cause: Exception,
    ):
        self.completed_parts = (
            completed_parts
        )

        self.total_parts = total_parts

        self.cause = cause

        message = (
            "PARTIAL_DELIVERY: "
            f"{completed_parts}/{total_parts} "
            "bagian Telegram terkirim, "
            "sisanya gagal; tidak dikirim ulang "
            "otomatis untuk mencegah duplikat. "
            f"Penyebab: {cause}"
        )

        super().__init__(message)


@dataclass(frozen=True)
class BroadcastSendResult:
    """Hasil pengiriman satu recipient.

    Satu broadcast template dapat menjadi LEBIH dari
    satu panggilan Telegram (mis. media + teks lanjutan).
    Field ``part_*`` membuat accounting itu jujur:
    kegagalan sebagian TIDAK PERNAH dilaporkan sebagai
    sukses penuh.
    """

    success: bool
    user_id: int
    media_type: str
    telegram_api_called: bool
    message_id: int | None

    part_count: int = 1
    completed_part_count: int = 1

    # Teks mengikuti media (media + caption oversized).
    follow_up_required: bool = False

    @property
    def fully_delivered(self) -> bool:
        return (
            self.success
            and not self.follow_up_required
            and self.completed_part_count
            == self.part_count
        )

    @property
    def partial_delivery(self) -> bool:
        return (
            self.telegram_api_called
            and self.completed_part_count > 0
            and not self.fully_delivered
        )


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

    if media_type == "text":
        if not caption.strip():
            raise BroadcastSnapshotInvalidError(
                "Caption broadcast kosong."
            )

        return

    # PHOTO/VIDEO: caption kosong/optional tetap VALID
    # (caption kosong adalah payload Telegram yang sah),
    # tetapi Telegram tetap butuh file_id.
    if (
        file_id is None
        or not file_id.strip()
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


def require_broadcast_snapshot_deliverable(
    *,
    media_type: str,
    caption: str,
) -> None:
    """Tolak snapshot yang akan melampaui batas bagian.

    Broadcast tidak boleh mengirim jumlah pesan yang
    tidak terbatas ke tiap recipient. Snapshot yang
    membutuhkan lebih dari
    ``MAX_TELEGRAM_PARTS_PER_BROADCAST`` panggilan
    Telegram adalah konfigurasi yang salah dan harus
    ditolak SEBELUM Telegram dipanggil, bukan dipotong
    diam-diam.
    """
    if not caption.strip():
        return

    try:
        required = len(
            build_telegram_chunks(
                caption
            )
        )

    except TelegramHtmlValidationError as exc:
        raise BroadcastSnapshotInvalidError(
            "Caption broadcast bukan Telegram "
            f"HTML yang valid: {exc}"
        ) from exc

    if media_type in {
        "photo",
        "video",
    } and not caption_fits_telegram_limit(
        caption,
        limit=(
            TELEGRAM_CAPTION_CHAR_LIMIT
        ),
    ):
        # Media (1) + teks lanjutan.
        required += 1

    if (
        required
        > MAX_TELEGRAM_PARTS_PER_BROADCAST
    ):
        raise BroadcastSnapshotInvalidError(
            "Broadcast membutuhkan "
            f"{required} pesan Telegram per "
            "recipient, melebihi batas aman "
            f"{MAX_TELEGRAM_PARTS_PER_BROADCAST}. "
            "Pendekkan caption broadcast."
        )


def _extract_message_id(
    result: Any,
) -> int | None:
    if not isinstance(result, dict):
        return None

    message_id = result.get(
        "message_id"
    )

    if not isinstance(
        message_id,
        int,
    ):
        return None

    return message_id


def send_broadcast_text_parts(
    *,
    client: TelegramApiClient,
    user_id: int,
    text: str,
    reply_markup: dict[str, Any] | None = None,
) -> tuple[int, int | None]:
    """Kirim ``text`` sebagai satu atau beberapa bagian.

    Setiap bagian memakai jalur Telegram yang sama
    (``sendMessage``). ``reply_markup`` HANYA disertakan
    pada bagian terakhir supaya tombol tidak muncul
    berkali-kali.

    Retry-safety:

    - jika bagian PERTAMA gagal, error asli naik apa
      adanya sehingga retry 429 milik worker tetap
      berlaku (belum ada bagian yang terkirim);
    - jika bagian KEDUA atau berikutnya gagal setelah
      ada bagian yang benar-benar terkirim, error
      dikonversi menjadi ``BroadcastPartialDeliveryError``
      supaya TIDAK ada retry seluruh snapshot yang akan
      menduplikasi bagian awal.

    Mengembalikan (jumlah bagian terkirim, message_id
    bagian pertama).
    """
    chunks = build_telegram_chunks(
        text
    )

    total = len(chunks)

    completed = 0
    first_message_id: int | None = None

    for position, chunk in enumerate(
        chunks
    ):
        is_last = (
            position == total - 1
        )

        try:
            result = client.send_message(
                chat_id=user_id,
                text=chunk.text,
                reply_markup=(
                    reply_markup
                    if is_last
                    else None
                ),
            )

        except Exception as exc:
            if completed == 0:
                raise

            raise BroadcastPartialDeliveryError(
                completed_parts=completed,
                total_parts=total,
                cause=exc,
            ) from exc

        if first_message_id is None:
            first_message_id = (
                _extract_message_id(
                    result
                )
            )

        completed += 1

    return (
        completed,
        first_message_id,
    )


def send_broadcast_snapshot(
    *,
    client: TelegramApiClient,
    user_id: int | None = None,
    chat_id: int | None = None,
    media_type: str,
    file_id: str | None,
    caption: str,
    button_text: str | None,
    button_url: str | None,
) -> BroadcastSendResult:
    if (user_id is None) == (chat_id is None):
        raise BroadcastSnapshotInvalidError(
            "Tepat satu target user_id atau chat_id wajib diisi."
        )

    destination_id = user_id if user_id is not None else chat_id
    assert destination_id is not None

    if user_id is not None and user_id <= 0:
        raise BroadcastSnapshotInvalidError(
            "Telegram user_id tidak valid."
        )
    if chat_id is not None and chat_id == 0:
        raise BroadcastSnapshotInvalidError(
            "Telegram chat_id tidak valid."
        )

    validate_broadcast_snapshot(
        media_type=media_type,
        file_id=file_id,
        caption=caption,
    )

    require_broadcast_snapshot_deliverable(
        media_type=media_type,
        caption=caption,
    )

    reply_markup = build_button_markup(
        button_text=button_text,
        button_url=button_url,
    )

    require_broadcast_live_gate()

    if user_id is not None:
        require_broadcast_recipient_allowed(
            user_id=user_id,
        )

    # -------------------------------------------------
    # TEXT
    # -------------------------------------------------
    if media_type == "text":
        part_count = len(
            build_telegram_chunks(
                caption
            )
        )

        completed, message_id = (
            send_broadcast_text_parts(
                client=client,
                user_id=destination_id,
                text=caption,
                reply_markup=reply_markup,
            )
        )

        return BroadcastSendResult(
            success=(
                completed == part_count
            ),
            user_id=destination_id,
            media_type="text",
            telegram_api_called=True,
            message_id=message_id,
            part_count=part_count,
            completed_part_count=(
                completed
            ),
            follow_up_required=False,
        )

    # -------------------------------------------------
    # PHOTO / VIDEO
    # -------------------------------------------------
    caption_is_blank = (
        not caption.strip()
    )

    caption_fits = (
        caption_fits_telegram_limit(
            caption,
            limit=(
                TELEGRAM_CAPTION_CHAR_LIMIT
            ),
        )
    )

    if caption_fits:
        caption_to_send: str | None = (
            caption
        )

        media_reply_markup = (
            reply_markup
        )

    else:
        # Caption melebihi batas Telegram: JANGAN
        # kirim caption oversized dan JANGAN truncate
        # diam-diam. Media dikirim TANPA caption, lalu
        # teks lengkap dikirim lewat jalur teks.
        # Button dipindah ke bagian teks TERAKHIR,
        # jadi media TIDAK boleh membawa reply_markup
        # (mencegah tombol ganda).
        caption_to_send = None

        media_reply_markup = None

    if media_type == "photo":
        media_result = client.send_photo(
            chat_id=destination_id,
            photo=file_id or "",
            caption=caption_to_send,
            reply_markup=media_reply_markup,
        )

    else:
        media_result = client.send_video(
            chat_id=destination_id,
            video=file_id or "",
            caption=caption_to_send,
            reply_markup=media_reply_markup,
        )

    message_id = _extract_message_id(
        media_result
    )

    # Caption kosong atau cukup: media adalah satu-satunya
    # bagian dan button ikut di media.
    if caption_is_blank or caption_fits:
        return BroadcastSendResult(
            success=True,
            user_id=destination_id,
            media_type=media_type,
            telegram_api_called=True,
            message_id=message_id,
            part_count=1,
            completed_part_count=1,
            follow_up_required=False,
        )

    # Media sudah terkirim. Teks lengkap WAJIB menyusul
    # lewat jalur teks; button dipindah ke bagian teks
    # terakhir karena media tidak membawa caption.
    text_parts = len(
        build_telegram_chunks(
            caption
        )
    )

    total_parts = 1 + text_parts

    completed_parts = 1  # media sudah terkirim

    try:
        follow_up_completed, _ = (
            send_broadcast_text_parts(
                client=client,
                user_id=destination_id,
                text=caption,
                reply_markup=reply_markup,
            )
        )

    except Exception as exc:
        # Media SUDAH terkirim. Kegagalan teks lanjutan
        # harus jujur: bukan sukses penuh, dan tidak
        # boleh dikirim ulang otomatis karena media dan
        # sebagian teks mungkin sudah diterima.
        if isinstance(
            exc,
            BroadcastPartialDeliveryError,
        ):
            # Sesuaikan hitungan: bagian teks yang sudah
            # dikirim DITAMBAH media yang sudah terkirim.
            raise BroadcastPartialDeliveryError(
                completed_parts=(
                    1 + exc.completed_parts
                ),
                total_parts=total_parts,
                cause=exc.cause,
            ) from exc

        raise BroadcastPartialDeliveryError(
            completed_parts=(
                completed_parts
            ),
            total_parts=total_parts,
            cause=exc,
        ) from exc

    completed_parts += follow_up_completed

    return BroadcastSendResult(
        success=(
            completed_parts
            == total_parts
        ),
        user_id=destination_id,
        media_type=media_type,
        telegram_api_called=True,
        message_id=message_id,
        part_count=total_parts,
        completed_part_count=(
            completed_parts
        ),
        follow_up_required=(
            completed_parts
            < total_parts
        ),
    )
