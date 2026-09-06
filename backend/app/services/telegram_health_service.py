from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings

from app.models import (
    BotRegistry,
)

from app.schemas.telegram_health import (
    TelegramBotIdentityData,
    TelegramChatHealthData,
    TelegramHealthData,
    TelegramRegistryCheckData,
)

from app.services.telegram_api_client import (
    TelegramApiError,
    get_payment_telegram_client,
)


def check_payment_telegram_health(
    db: Session,
    *,
    chat_id: int | None = None,
) -> TelegramHealthData:
    if (
        settings.telegram_healthcheck_enabled
        is not True
    ):
        raise TelegramApiError(
            "Telegram health check "
            "dinonaktifkan."
        )

    client = (
        get_payment_telegram_client()
    )

    me = client.get_me()

    telegram_bot_id = int(
        me["id"]
    )

    telegram_username = (
        me.get(
            "username"
        )
    )

    registry = db.scalar(
        select(BotRegistry)
        .where(
            BotRegistry.bot_key
            == "payment"
        )
        .limit(1)
    )

    warnings: list[str] = []

    if registry is None:
        registry_check = (
            TelegramRegistryCheckData(
                registry_found=False,

                registry_bot_id=None,

                registry_username=None,

                bot_id_match=None,

                username_match=None,
            )
        )

        warnings.append(
            "Bot payment belum ditemukan "
            "di Bot Registry."
        )

    else:
        registry_bot_id = (
            registry.telegram_bot_id
        )

        registry_username = (
            registry.username
        )

        bot_id_match = (
            str(
                telegram_bot_id
            )
            == str(
                registry_bot_id
            )
            if registry_bot_id
            else None
        )

        username_match = None

        if (
            registry_username
            and telegram_username
        ):
            username_match = (
                registry_username
                .lstrip("@")
                .lower()
                ==
                telegram_username
                .lstrip("@")
                .lower()
            )

        registry_check = (
            TelegramRegistryCheckData(
                registry_found=True,

                registry_bot_id=(
                    registry_bot_id
                ),

                registry_username=(
                    registry_username
                ),

                bot_id_match=(
                    bot_id_match
                ),

                username_match=(
                    username_match
                ),
            )
        )

        if (
            bot_id_match
            is False
        ):
            warnings.append(
                "Telegram bot ID tidak cocok "
                "dengan Bot Registry."
            )

        if (
            username_match
            is False
        ):
            warnings.append(
                "Telegram username tidak cocok "
                "dengan Bot Registry."
            )

    if chat_id is None:
        chat_health = (
            TelegramChatHealthData(
                checked=False,

                chat_id=None,

                title=None,

                chat_type=None,

                bot_member_status=None,

                is_admin=None,

                can_restrict_members=None,

                can_invite_users=None,
            )
        )

    else:
        chat = client.get_chat(
            chat_id=chat_id
        )

        member = (
            client.get_chat_member(
                chat_id=chat_id,
                user_id=(
                    telegram_bot_id
                ),
            )
        )

        member_status = (
            member.get(
                "status"
            )
        )

        is_admin = (
            member_status
            in {
                "administrator",
                "creator",
            }
        )

        can_restrict_members = (
            member.get(
                "can_restrict_members"
            )
        )

        can_invite_users = (
            member.get(
                "can_invite_users"
            )
        )

        chat_health = (
            TelegramChatHealthData(
                checked=True,

                chat_id=chat_id,

                title=chat.get(
                    "title"
                ),

                chat_type=chat.get(
                    "type"
                ),

                bot_member_status=(
                    member_status
                ),

                is_admin=(
                    is_admin
                ),

                can_restrict_members=(
                    can_restrict_members
                ),

                can_invite_users=(
                    can_invite_users
                ),
            )
        )

        if not is_admin:
            warnings.append(
                "Bot bukan administrator "
                "pada chat tersebut."
            )

        if (
            can_restrict_members
            is not True
        ):
            warnings.append(
                "Bot belum mempunyai hak "
                "restrict/ban member."
            )

        if (
            can_invite_users
            is not True
        ):
            warnings.append(
                "Bot belum mempunyai hak "
                "invite user/link."
            )

    live_enabled = (
        settings.telegram_live_execution
        is True
    )

    return TelegramHealthData(
        bot_key="payment",

        api_reachable=True,

        live_execution_enabled=(
            live_enabled
        ),

        mutation_blocked=(
            not live_enabled
        ),

        identity=(
            TelegramBotIdentityData(
                id=telegram_bot_id,

                username=(
                    telegram_username
                ),

                first_name=(
                    me.get(
                        "first_name"
                    )
                ),

                is_bot=bool(
                    me.get(
                        "is_bot"
                    )
                ),
            )
        ),

        registry=(
            registry_check
        ),

        chat=(
            chat_health
        ),

        warnings=warnings,
    )