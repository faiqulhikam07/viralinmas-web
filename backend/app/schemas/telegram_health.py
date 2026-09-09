from pydantic import BaseModel


class TelegramBotIdentityData(
    BaseModel
):
    id: int

    username: str | None

    first_name: str | None

    is_bot: bool


class TelegramRegistryCheckData(
    BaseModel
):
    registry_found: bool

    registry_bot_id: str | None
    registry_username: str | None

    bot_id_match: bool | None
    username_match: bool | None


class TelegramChatHealthData(
    BaseModel
):
    checked: bool

    chat_id: int | None

    title: str | None

    chat_type: str | None

    bot_member_status: str | None

    is_admin: bool | None

    can_restrict_members: bool | None

    can_invite_users: bool | None


class TelegramHealthData(
    BaseModel
):
    bot_key: str

    api_reachable: bool

    live_execution_enabled: bool

    mutation_blocked: bool

    identity: (
        TelegramBotIdentityData
        | None
    )

    registry: TelegramRegistryCheckData

    chat: TelegramChatHealthData

    warnings: list[str]