from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import (
    BaseSettings,
    SettingsConfigDict,
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "VIRALINMAS API"

    app_env: Literal[
        "development",
        "test",
        "staging",
        "production",
    ] = "development"

    api_v1_prefix: str = "/api/v1"

    database_url: str = Field(
        env="DATABASE_URL"
    )

    frontend_origin: str = (
        "http://localhost:3000"
    )

    bot_heartbeat_secret: str = (
        "change-me-heartbeat"
    )

    bot_offline_after_seconds: int = 300

    telegram_api_base_url: str = (
        "https://api.telegram.org"
    )

    telegram_payment_bot_token: (
        SecretStr | None
    ) = None

    telegram_healthcheck_enabled: bool = True

    telegram_live_execution: bool = False

    telegram_membership_execution_enabled: bool = False

    telegram_transaction_execution_enabled: bool = False

    telegram_transaction_staging_execution_enabled: bool = False

    telegram_transaction_staging_expected_bot_id: int = 0

    telegram_transaction_staging_user_ids: str = ""

    telegram_transaction_staging_chat_ids: str = ""

    telegram_transaction_staging_package_ids: str = ""

    telegram_transaction_staging_static_links: str = ""

    # Exact database identity for CONTROLLED B11 Telegram transaction
    # staging. Kept separate from ``payment_import_staging_*`` on purpose:
    # B11 controlled transaction staging and payment-import rehearsal
    # staging are different domains and must be able to move
    # independently. These are assertions only; the connection string
    # (and its password) stays in DATABASE_URL.

    telegram_transaction_staging_db_host: str = ""

    telegram_transaction_staging_db_port: int = 0

    telegram_transaction_staging_db_name: str = ""

    telegram_transaction_staging_db_user: str = ""

    telegram_support_execution_enabled: bool = False

    telegram_broadcast_execution_enabled: bool = False

    telegram_broadcast_max_attempts: int = 3

    telegram_broadcast_rate_limit_seconds: float = 0.08

    telegram_broadcast_retry_base_seconds: float = 2.0

    telegram_broadcast_staging_user_ids: str = ""

    telegram_payment_expected_bot_id: int = 0

    telegram_request_timeout_seconds: float = 10.0

    payment_import_production_database: str = ""

    payment_import_staging_database: str = ""

    payment_import_staging_host: str = ""

    payment_import_staging_port: int = 0

    payment_import_staging_user: str = ""

    payment_import_allow_production: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
