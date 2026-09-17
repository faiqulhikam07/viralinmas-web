"""Monitor Bot V1 Telegram transport (MON-001, MON-008).

Injectable transport over the existing Telegram HTTP infrastructure.
Production path reuses TelegramApiClient; tests inject a fake.
Only error CLASS names are ever recorded — never tokens, URLs, or
message content.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass
from typing import Any, Protocol

import httpx

from app.services.telegram_api_client import (
    TelegramApiClient,
    TelegramApiError,
    TelegramBotTokenMissingError,
)
from app.services.telegram_limits import TELEGRAM_MESSAGE_CHAR_LIMIT


class MonitorSendOutcome(str, enum.Enum):
    SENT = "sent"
    FAILED = "failed"
    AMBIGUOUS = "ambiguous"


@dataclass(frozen=True)
class MonitorSendResult:
    outcome: MonitorSendOutcome
    error_class: str | None = None
    message_id: int | None = None


class MonitorTransportError(Exception):
    """Transport-level failure (network/API shape). Carries class name only."""

    def __init__(self, error_class: str):
        super().__init__(f"Monitor transport failed: {error_class}")
        self.error_class = error_class


class MonitorTransport(Protocol):
    def get_updates(
        self,
        *,
        offset: int | None = None,
        timeout: int = 5,
    ) -> list[dict[str, Any]]: ...

    def send_message(
        self,
        *,
        chat_id: int,
        text: str,
    ) -> MonitorSendResult: ...


def fit_telegram_text(text: str, *, limit: int = TELEGRAM_MESSAGE_CHAR_LIMIT) -> str:
    """Truncate to the Telegram message limit (no split loop for ops replies)."""
    if len(text) <= limit:
        return text
    suffix = "\n…(dipotong)"
    return text[: limit - len(suffix)] + suffix


def classify_send_error(exc: BaseException) -> MonitorSendOutcome:
    """FAILED only on explicit Telegram API rejection (has error_code).

    Timeouts, connection errors, and unknown shapes are AMBIGUOUS:
    the message may have been delivered, so callers must back off
    instead of blind-resending.
    """
    if isinstance(exc, TelegramApiError):
        if isinstance(exc.__cause__, httpx.HTTPError):
            return MonitorSendOutcome.AMBIGUOUS
        message = str(exc)
        if "Tidak dapat terhubung" in message or "non-JSON" in message:
            return MonitorSendOutcome.AMBIGUOUS
        if exc.error_code is not None:
            return MonitorSendOutcome.FAILED
        return MonitorSendOutcome.AMBIGUOUS
    if isinstance(exc, (httpx.HTTPError, TimeoutError)):
        return MonitorSendOutcome.AMBIGUOUS
    return MonitorSendOutcome.AMBIGUOUS


class TelegramMonitorTransport:
    """Production transport. Token comes from the monitor namespace only."""

    def __init__(self, *, client: TelegramApiClient):
        self._client = client

    def get_updates(
        self,
        *,
        offset: int | None = None,
        timeout: int = 5,
    ) -> list[dict[str, Any]]:
        try:
            return self._client.get_updates(offset=offset, timeout=timeout)
        except Exception as exc:  # noqa: BLE001
            raise MonitorTransportError(exc.__class__.__name__) from None

    def send_message(
        self,
        *,
        chat_id: int,
        text: str,
    ) -> MonitorSendResult:
        payload = fit_telegram_text(text)
        try:
            result = self._client.send_message(chat_id=chat_id, text=payload)
        except Exception as exc:  # noqa: BLE001
            return MonitorSendResult(
                outcome=classify_send_error(exc),
                error_class=exc.__class__.__name__[:100],
            )
        message_id = result.get("message_id") if isinstance(result, dict) else None
        return MonitorSendResult(
            outcome=MonitorSendOutcome.SENT,
            message_id=message_id if isinstance(message_id, int) else None,
        )


def get_monitor_telegram_client(settings_obj) -> TelegramApiClient:
    """Build the monitor client from its own token namespace.

    Refuses to start when the monitor token is missing or identical to
    the payment token (namespace confusion fail-closed).
    """
    token = settings_obj.monitor_bot_token
    if token is None:
        raise TelegramBotTokenMissingError("MONITOR_BOT_TOKEN belum dikonfigurasi.")
    monitor_value = token.get_secret_value()
    if not monitor_value or not monitor_value.strip():
        raise TelegramBotTokenMissingError("MONITOR_BOT_TOKEN belum dikonfigurasi.")
    payment = getattr(settings_obj, "telegram_payment_bot_token", None)
    if payment is not None:
        payment_value = payment.get_secret_value()
        if payment_value and payment_value == monitor_value:
            raise ValueError("MONITOR_BOT_TOKEN tidak boleh sama dengan payment token.")
    return TelegramApiClient(token=monitor_value)
