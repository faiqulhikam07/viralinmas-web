from typing import Any

import httpx

from app.core.config import settings


class TelegramApiError(Exception):
    def __init__(
        self,
        message: str,
        *,
        error_code: int | None = None,
        description: str | None = None,
        retry_after: float | None = None,
    ):
        super().__init__(
            message
        )

        self.error_code = (
            error_code
        )

        self.description = (
            description
        )

        self.retry_after = (
            retry_after
        )


class TelegramBotTokenMissingError(
    TelegramApiError
):
    pass


class TelegramApiClient:
    def __init__(
        self,
        *,
        token: str,
    ):
        clean_token = (
            token.strip()
        )

        if not clean_token:
            raise TelegramBotTokenMissingError(
                "Telegram bot token tidak tersedia."
            )

        self._token = clean_token

        self._base_url = (
            settings.telegram_api_base_url
            .rstrip("/")
        )

        self._timeout = (
            settings.telegram_request_timeout_seconds
        )


    def _request(
        self,
        method_name: str,
        *,
        payload: dict[
            str,
            Any
        ] | None = None,
    ) -> Any:
        url = (
            f"{self._base_url}/bot"
            f"{self._token}/"
            f"{method_name}"
        )

        try:
            with httpx.Client(
                timeout=self._timeout
            ) as client:
                response = client.post(
                    url,
                    json=(
                        payload
                        or {}
                    ),
                )

        except httpx.HTTPError as exc:
            raise TelegramApiError(
                "Tidak dapat terhubung ke "
                "Telegram Bot API."
            ) from exc

        try:
            body = response.json()

        except ValueError as exc:
            raise TelegramApiError(
                "Telegram mengembalikan "
                "response non-JSON."
            ) from exc

        if (
            not response.is_success
            or body.get("ok")
            is not True
        ):
            error_code = body.get(
                "error_code"
            )

            description = body.get(
                "description"
            )

            parameters = (
                body.get("parameters")
                or {}
            )

            retry_after = (
                parameters.get(
                    "retry_after"
                )
            )

            if not isinstance(
                retry_after,
                (int, float),
            ):
                retry_after = None

            raise TelegramApiError(
                description
                or (
                    "Telegram API request "
                    "gagal."
                ),
                error_code=(
                    error_code
                ),
                description=(
                    description
                ),
                retry_after=(
                    retry_after
                ),
            )

        return body.get(
            "result"
        )


    def get_updates(
        self,
        *,
        offset: int | None = None,
        timeout: int = 5,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """Long-poll Telegram updates (additive; payment behavior unchanged)."""
        payload: dict[str, Any] = {
            "timeout": timeout,
            "limit": limit,
        }
        if offset is not None:
            payload["offset"] = offset
        result = self._request(
            "getUpdates",
            payload=payload,
        )
        if not isinstance(result, list):
            raise TelegramApiError(
                "Response getUpdates tidak valid."
            )
        return result


    def get_me(
        self,
    ) -> dict[str, Any]:
        result = self._request(
            "getMe"
        )

        if not isinstance(
            result,
            dict,
        ):
            raise TelegramApiError(
                "Response getMe tidak valid."
            )

        return result


    def get_chat(
        self,
        *,
        chat_id: int | str,
    ) -> dict[str, Any]:
        result = self._request(
            "getChat",
            payload={
                "chat_id": chat_id,
            },
        )

        if not isinstance(
            result,
            dict,
        ):
            raise TelegramApiError(
                "Response getChat tidak valid."
            )

        return result


    def get_chat_member(
        self,
        *,
        chat_id: int | str,
        user_id: int,
    ) -> dict[str, Any]:
        result = self._request(
            "getChatMember",
            payload={
                "chat_id": chat_id,
                "user_id": user_id,
            },
        )

        if not isinstance(
            result,
            dict,
        ):
            raise TelegramApiError(
                "Response getChatMember "
                "tidak valid."
            )

        return result


    def send_message(
        self,
        *,
        chat_id: int | str,
        text: str,
        reply_markup: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "HTML",
        }

        if reply_markup is not None:
            payload["reply_markup"] = reply_markup

        result = self._request(
            "sendMessage",
            payload=payload,
        )

        if not isinstance(result, dict):
            raise TelegramApiError(
                "Response sendMessage tidak valid."
            )

        return result


    def send_photo(
        self,
        *,
        chat_id: int | str,
        photo: str,
        caption: str | None,
        reply_markup: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "chat_id": chat_id,
            "photo": photo,
            "parse_mode": "HTML",
        }

        # Caption None berarti media dikirim TANPA
        # caption (payload Telegram yang sah). Caption
        # yang tidak melewati jalur ini tidak pernah
        # dikirim kosong/oversized secara diam-diam.
        if caption is not None:
            payload["caption"] = caption

        if reply_markup is not None:
            payload["reply_markup"] = reply_markup

        result = self._request(
            "sendPhoto",
            payload=payload,
        )

        if not isinstance(result, dict):
            raise TelegramApiError(
                "Response sendPhoto tidak valid."
            )

        return result


    def send_video(
        self,
        *,
        chat_id: int | str,
        video: str,
        caption: str | None,
        reply_markup: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "chat_id": chat_id,
            "video": video,
            "parse_mode": "HTML",
        }

        if caption is not None:
            payload["caption"] = caption

        if reply_markup is not None:
            payload["reply_markup"] = reply_markup

        result = self._request(
            "sendVideo",
            payload=payload,
        )

        if not isinstance(result, dict):
            raise TelegramApiError(
                "Response sendVideo tidak valid."
            )

        return result


    def create_chat_invite_link(
        self,
        *,
        chat_id: int | str,
        name: str | None = None,
        creates_join_request: bool = True,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "chat_id": chat_id,
            "creates_join_request": creates_join_request,
        }
        if name:
            payload["name"] = name

        result = self._request(
            "createChatInviteLink",
            payload=payload,
        )
        if not isinstance(result, dict):
            raise TelegramApiError(
                "Response createChatInviteLink tidak valid."
            )
        return result


    def revoke_chat_invite_link(
        self,
        *,
        chat_id: int | str,
        invite_link: str,
    ) -> dict[str, Any]:
        result = self._request(
            "revokeChatInviteLink",
            payload={
                "chat_id": chat_id,
                "invite_link": invite_link,
            },
        )
        if not isinstance(result, dict):
            raise TelegramApiError(
                "Response revokeChatInviteLink tidak valid."
            )
        return result


    def ban_chat_member(
        self,
        *,
        chat_id: int | str,
        user_id: int,
    ) -> bool:
        result = self._request(
            "banChatMember",
            payload={
                "chat_id": chat_id,
                "user_id": user_id,
                "revoke_messages": False,
            },
        )

        return result is True


    def unban_chat_member(
        self,
        *,
        chat_id: int | str,
        user_id: int,
    ) -> bool:
        result = self._request(
            "unbanChatMember",
            payload={
                "chat_id": chat_id,
                "user_id": user_id,
                "only_if_banned": True,
            },
        )

        return result is True


def get_payment_telegram_client(
) -> TelegramApiClient:
    secret = (
        settings.telegram_payment_bot_token
    )

    if secret is None:
        raise TelegramBotTokenMissingError(
            "TELEGRAM_PAYMENT_BOT_TOKEN "
            "belum dikonfigurasi."
        )

    return TelegramApiClient(
        token=(
            secret.get_secret_value()
        )
    )