from dataclasses import (
    asdict,
    dataclass,
)
from typing import Any, Protocol

from app.core.config import settings
from app.services.telegram_api_client import (
    TelegramApiClient,
)


class TelegramExecutionError(
    Exception
):
    pass


class TelegramLiveExecutionDisabledError(
    TelegramExecutionError
):
    pass


@dataclass(
    frozen=True
)
class TelegramExecutionResult:
    success: bool

    operation: str
    execution_mode: str

    telegram_api_called: bool

    message: str

    details: dict[
        str,
        Any
    ]

    def to_dict(
        self,
    ) -> dict[
        str,
        Any
    ]:
        return asdict(
            self
        )


class TelegramExecutor(
    Protocol
):
    def revoke_membership(
        self,
        *,
        bot_key: str,
        user_id: int,
        chat_id: int | None,
        package_id: int | None,
        payload: dict[
            str,
            Any
        ],
    ) -> TelegramExecutionResult:
        ...


    def restore_membership(
        self,
        *,
        bot_key: str,
        user_id: int,
        chat_id: int | None,
        package_id: int | None,
        payload: dict[
            str,
            Any
        ],
    ) -> TelegramExecutionResult:
        ...


    def provision_invite_link(
        self,
        *,
        bot_key: str,
        user_id: int,
        chat_id: int,
        package_id: int,
        package_name: str,
    ) -> TelegramExecutionResult:
        ...


    def send_invite_link_message(
        self,
        *,
        bot_key: str,
        user_id: int,
        chat_id: int,
        invite_link: str,
        package_name: str,
    ) -> TelegramExecutionResult:
        ...


class DryRunTelegramExecutor:
    def _validate(
        self,
        *,
        bot_key: str,
        user_id: int,
        chat_id: int | None,
    ) -> None:
        if not bot_key.strip():
            raise TelegramExecutionError(
                "bot_key tidak tersedia."
            )

        if user_id <= 0:
            raise TelegramExecutionError(
                "Telegram user_id "
                "tidak valid."
            )

        if chat_id is None:
            raise TelegramExecutionError(
                "chat_id tidak tersedia."
            )


    def revoke_membership(
        self,
        *,
        bot_key: str,
        user_id: int,
        chat_id: int | None,
        package_id: int | None,
        payload: dict[
            str,
            Any
        ],
    ) -> TelegramExecutionResult:
        self._validate(
            bot_key=bot_key,
            user_id=user_id,
            chat_id=chat_id,
        )

        return TelegramExecutionResult(
            success=True,

            operation=(
                "ban_chat_member"
            ),

            execution_mode=(
                "dry_run"
            ),

            telegram_api_called=False,

            message=(
                "Dry-run revoke selesai. "
                "Telegram tidak dipanggil."
            ),

            details={
                "bot_key": bot_key,
                "user_id": user_id,
                "chat_id": chat_id,
                "package_id": package_id,

                "membership_action": (
                    "revoke"
                ),

                "would_call_telegram": (
                    True
                ),

                "telegram_method": (
                    "banChatMember"
                ),

                "operation_id": (
                    payload.get(
                        "operation_id"
                    )
                ),
            },
        )


    def restore_membership(
        self,
        *,
        bot_key: str,
        user_id: int,
        chat_id: int | None,
        package_id: int | None,
        payload: dict[
            str,
            Any
        ],
    ) -> TelegramExecutionResult:
        self._validate(
            bot_key=bot_key,
            user_id=user_id,
            chat_id=chat_id,
        )

        return TelegramExecutionResult(
            success=True,

            operation=(
                "unban_chat_member"
            ),

            execution_mode=(
                "dry_run"
            ),

            telegram_api_called=False,

            message=(
                "Dry-run restore selesai. "
                "Telegram tidak dipanggil."
            ),

            details={
                "bot_key": bot_key,
                "user_id": user_id,
                "chat_id": chat_id,
                "package_id": package_id,

                "membership_action": (
                    "restore"
                ),

                "would_call_telegram": (
                    True
                ),

                "telegram_method": (
                    "unbanChatMember"
                ),

                "operation_id": (
                    payload.get(
                        "operation_id"
                    )
                ),
            },
        )


    def provision_invite_link(
        self,
        *,
        bot_key: str,
        user_id: int,
        chat_id: int,
        package_id: int,
        package_name: str,
    ) -> TelegramExecutionResult:
        self._validate(
            bot_key=bot_key,
            user_id=user_id,
            chat_id=chat_id,
        )

        return TelegramExecutionResult(
            success=True,

            operation=(
                "create_chat_invite_link"
            ),

            execution_mode=(
                "dry_run"
            ),

            telegram_api_called=False,

            message=(
                "Dry-run provision invite link selesai. "
                "Telegram tidak dipanggil."
            ),

            details={
                "bot_key": bot_key,
                "user_id": user_id,
                "chat_id": chat_id,
                "package_id": package_id,
                "package_name": package_name,
                "would_call_telegram": True,
                "telegram_method": (
                    "createChatInviteLink"
                ),
            },
        )


    def send_invite_link_message(
        self,
        *,
        bot_key: str,
        user_id: int,
        chat_id: int,
        invite_link: str,
        package_name: str,
    ) -> TelegramExecutionResult:
        self._validate(
            bot_key=bot_key,
            user_id=user_id,
            chat_id=chat_id,
        )

        return TelegramExecutionResult(
            success=True,

            operation=(
                "send_invite_link_message"
            ),

            execution_mode=(
                "dry_run"
            ),

            telegram_api_called=False,

            message=(
                "Dry-run send invite link selesai. "
                "Telegram tidak dipanggil."
            ),

            details={
                "bot_key": bot_key,
                "user_id": user_id,
                "chat_id": chat_id,
                "invite_link": invite_link,
                "package_name": package_name,
                "would_call_telegram": True,
                "telegram_method": (
                    "sendMessage"
                ),
            },
        )


class LiveTelegramExecutor:
    def __init__(
        self,
        *,
        client: TelegramApiClient,
    ):
        self.client = client


    def _require_live_gate(
        self,
        *,
        payload: dict[
            str,
            Any
        ],
    ) -> None:
        if (
            settings.telegram_live_execution
            is not True
        ):
            raise TelegramLiveExecutionDisabledError(
                "Telegram live execution "
                "diblokir oleh konfigurasi "
                "TELEGRAM_LIVE_EXECUTION=false."
            )

        if (
            payload.get(
                "execution_enabled"
            )
            is not True
        ):
            raise TelegramLiveExecutionDisabledError(
                "Telegram live execution "
                "diblokir karena job memiliki "
                "execution_enabled != true."
            )


    def _validate(
        self,
        *,
        bot_key: str,
        user_id: int,
        chat_id: int | None,
    ) -> int:
        if (
            bot_key
            != "payment"
        ):
            raise TelegramExecutionError(
                "Live executor saat ini "
                "hanya mendukung bot payment."
            )

        if user_id <= 0:
            raise TelegramExecutionError(
                "Telegram user_id "
                "tidak valid."
            )

        if chat_id is None:
            raise TelegramExecutionError(
                "chat_id tidak tersedia."
            )

        return chat_id


    def revoke_membership(
        self,
        *,
        bot_key: str,
        user_id: int,
        chat_id: int | None,
        package_id: int | None,
        payload: dict[
            str,
            Any
        ],
    ) -> TelegramExecutionResult:
        self._require_live_gate(
            payload=payload
        )

        resolved_chat_id = (
            self._validate(
                bot_key=bot_key,
                user_id=user_id,
                chat_id=chat_id,
            )
        )

        success = (
            self.client.ban_chat_member(
                chat_id=(
                    resolved_chat_id
                ),
                user_id=user_id,
            )
        )

        return TelegramExecutionResult(
            success=success,

            operation=(
                "ban_chat_member"
            ),

            execution_mode="live",

            telegram_api_called=True,

            message=(
                "Telegram banChatMember "
                "berhasil dipanggil."
            ),

            details={
                "bot_key": bot_key,
                "user_id": user_id,
                "chat_id": (
                    resolved_chat_id
                ),
                "package_id": package_id,
            },
        )


    def restore_membership(
        self,
        *,
        bot_key: str,
        user_id: int,
        chat_id: int | None,
        package_id: int | None,
        payload: dict[
            str,
            Any
        ],
    ) -> TelegramExecutionResult:
        self._require_live_gate(
            payload=payload
        )

        resolved_chat_id = (
            self._validate(
                bot_key=bot_key,
                user_id=user_id,
                chat_id=chat_id,
            )
        )

        success = (
            self.client.unban_chat_member(
                chat_id=(
                    resolved_chat_id
                ),
                user_id=user_id,
            )
        )

        return TelegramExecutionResult(
            success=success,

            operation=(
                "unban_chat_member"
            ),

            execution_mode="live",

            telegram_api_called=True,

            message=(
                "Telegram unbanChatMember "
                "berhasil dipanggil."
            ),

            details={
                "bot_key": bot_key,
                "user_id": user_id,
                "chat_id": (
                    resolved_chat_id
                ),
                "package_id": package_id,
            },
        )


    def provision_invite_link(
        self,
        *,
        bot_key: str,
        user_id: int,
        chat_id: int,
        package_id: int,
        package_name: str,
    ) -> TelegramExecutionResult:
        self._require_live_gate(
            payload={"execution_enabled": True}
        )

        resolved_chat_id = (
            self._validate(
                bot_key=bot_key,
                user_id=user_id,
                chat_id=chat_id,
            )
        )

        telegram_name = f"vm-u{user_id}-p{package_id}"[:32]

        invite_result = (
            self.client.create_chat_invite_link(
                chat_id=resolved_chat_id,
                name=telegram_name,
                creates_join_request=True,
            )
        )

        invite_link = str(
            invite_result.get("invite_link") or ""
        ).strip()

        if not invite_link:
            raise TelegramExecutionError(
                "Telegram tidak mengembalikan "
                "invite_link yang valid."
            )

        return TelegramExecutionResult(
            success=True,

            operation=(
                "create_chat_invite_link"
            ),

            execution_mode="live",

            telegram_api_called=True,

            message=(
                "Telegram createChatInviteLink "
                "berhasil dipanggil."
            ),

            details={
                "bot_key": bot_key,
                "user_id": user_id,
                "chat_id": resolved_chat_id,
                "package_id": package_id,
                "package_name": package_name,
                "invite_link": invite_link,
                "invite_result": invite_result,
            },
        )


    def send_invite_link_message(
        self,
        *,
        bot_key: str,
        user_id: int,
        chat_id: int,
        invite_link: str,
        package_name: str,
    ) -> TelegramExecutionResult:
        self._require_live_gate(
            payload={"execution_enabled": True}
        )

        self._validate(
            bot_key=bot_key,
            user_id=user_id,
            chat_id=chat_id,
        )

        text = (
            f"Halo! Anda telah diundang kembali "
            f"ke grup <b>{package_name}</b>.\n\n"
            f"Klik link berikut untuk bergabung:\n"
            f"{invite_link}"
        )

        result = (
            self.client.send_message(
                chat_id=user_id,
                text=text,
            )
        )

        return TelegramExecutionResult(
            success=True,

            operation=(
                "send_invite_link_message"
            ),

            execution_mode="live",

            telegram_api_called=True,

            message=(
                "Telegram sendMessage "
                "berhasil dipanggil."
            ),

            details={
                "bot_key": bot_key,
                "user_id": user_id,
                "chat_id": chat_id,
                "invite_link": invite_link,
                "package_name": package_name,
                "message_result": result,
            },
        )
