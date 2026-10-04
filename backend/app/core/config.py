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

    # Empty by default so heartbeat authentication fails closed until an
    # owner configures a deployment-specific secret.
    bot_heartbeat_secret: str = ""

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

    # Phase 2B backup/restore foundation. Identity assertions only — the
    # connection string (and its password) stays in DATABASE_URL. Defaults
    # FAIL CLOSED: unset/zero values refuse to run rather than assuming a
    # safe default.
    backup_output_dir: str = ""

    backup_pg_dump_bin: str = "pg_dump"

    backup_pg_restore_bin: str = "pg_restore"

    backup_retention_keep_last: int = 0

    backup_retention_keep_days: int = 0

    backup_source_db_host: str = ""

    backup_source_db_port: int = 0

    backup_source_db_name: str = ""

    backup_source_db_user: str = ""

    backup_source_allowed_hosts: str = "127.0.0.1,localhost"

    backup_forbidden_db_names: str = "viralinmas,viralinmas_production,postgres"

    # Restore-drill disposable target identity. The drill refuses any
    # target that does not match EXACTLY (host in loopback allowlist,
    # explicit port, exact database/user). Production names are refused
    # unconditionally.
    #
    # Dedicated target connection string. Empty is refused: restore drills
    # must never fall back to DATABASE_URL because that is the record/source
    # database and must not be reset.
    restore_drill_database_url: str = ""

    restore_drill_db_host: str = ""

    restore_drill_db_port: int = 0

    restore_drill_db_name: str = ""

    restore_drill_db_user: str = ""

    restore_drill_allowed_hosts: str = "127.0.0.1,localhost"

    # Comma-separated database names that must never be a restore target.
    restore_forbidden_db_names: str = "viralinmas,viralinmas_production,postgres"

    # --- Phase 2C operational monitoring (read-only collectors) ---

    # OPS-008: resource thresholds. Must satisfy 0 < warning < critical <= 100.
    ops_disk_warning_percent: float = 80.0

    ops_disk_critical_percent: float = 92.0

    ops_memory_warning_percent: float = 85.0

    ops_memory_critical_percent: float = 95.0

    # OPS-009: certificate expiry thresholds (days). Must satisfy
    # 0 < critical < warning. Domains are configured server-side only;
    # no API accepts arbitrary hosts (SSRF-safe).
    ops_tls_domains: str = ""

    ops_tls_warning_days: float = 30.0

    ops_tls_critical_days: float = 7.0

    ops_tls_timeout_seconds: float = 5.0

    # --- Monitor Bot V1 (MON-001..009, internal OWNER/ADMIN only) ---
    # Token namespace sendiri; tidak pernah memakai payment token.
    monitor_bot_token: (
        SecretStr | None
    ) = None

    # Format: "telegram_id:admin_username,telegram_id:admin_username,..."
    # Contoh bentuk (dummy): "1001:owner-user,1002:admin-user".
    # Fail closed: kosong/invalid -> runner menolak start.
    monitor_bot_allowed_operators: str = ""

    monitor_bot_poll_interval_seconds: float = 5.0

    monitor_bot_poll_timeout_seconds: float = 30.0

    monitor_bot_notify_enabled: bool = False

    # Subset dari INFO,WARNING,CRITICAL.
    monitor_bot_notify_severities: str = "CRITICAL,WARNING"

    monitor_bot_page_size: int = 10

    # CSRF: comma-separated allowed origins for mutating requests.
    # Empty string means use frontend_origin as single allowed value.
    csrf_allowed_origins: str = ""

    customer_session_ttl_hours: int = 12

    customer_telegram_login_request_ttl_minutes: int = Field(
        default=5,
        ge=1,
        le=60,
    )

    customer_telegram_auth_bot_key: str = ""
    customer_telegram_proof_key_id: str = ""
    customer_telegram_proof_secret: SecretStr | None = None
    customer_telegram_proof_max_skew_seconds: int = Field(
        default=120, ge=1, le=900
    )

    # AUTH-011: DB-backed budgets for the unauthenticated customer Telegram
    # login surfaces (browser request/status/exchange + trusted bot proof).
    # Counted per source identity inside one shared window; a bounded global
    # budget additionally caps login-request creation.
    customer_telegram_rate_limit_window_minutes: int = Field(
        default=10, ge=1, le=60
    )
    customer_telegram_request_rate_limit: int = Field(default=10, ge=1, le=1000)
    customer_telegram_status_rate_limit: int = Field(default=1200, ge=10, le=100_000)
    customer_telegram_exchange_rate_limit: int = Field(default=10, ge=1, le=1000)
    customer_telegram_proof_rate_limit: int = Field(default=120, ge=1, le=100_000)
    customer_telegram_proof_credential_rate_limit: int = Field(
        default=600, ge=1, le=1_000_000
    )

    customer_telegram_login_bot_token: SecretStr | None = None
    customer_telegram_login_bot_web_url: str = "http://localhost:8000"
    customer_telegram_login_bot_poll_interval_seconds: float = 1.0
    customer_telegram_login_bot_poll_timeout_seconds: int = 30

    # COM-008 payment gateway adapter (provider-neutral). Empty/disabled by
    # default so nothing calls a real gateway until an owner provisions
    # deployment-specific values. Secrets use SecretStr; names only in docs.
    commerce_payment_gateway_enabled: bool = False
    commerce_payment_gateway_provider: str = ""
    commerce_payment_gateway_base_url: str = ""
    commerce_payment_gateway_merchant_id: str = ""
    commerce_payment_gateway_api_key: SecretStr | None = None
    commerce_payment_gateway_webhook_secret: SecretStr | None = None
    commerce_payment_gateway_sandbox_mode: bool = True

# COM-008 DOKU Checkout V1. Dedicated sandbox-only credentials keep the
    # provider contract explicit and avoid overloading the earlier generic
    # spike settings. Disabled/empty defaults fail closed.
    doku_sandbox_enabled: bool = False
    doku_sandbox_base_url: str = "https://api-sandbox.doku.com"
    doku_client_id: str = ""
    doku_secret_key: SecretStr | None = None
    doku_request_timeout_seconds: float = Field(default=10.0, ge=1.0, le=30.0)
    doku_payment_due_date_minutes: int = Field(default=60, ge=1, le=999_999)
    doku_sandbox_mode: bool = True

    # COM-008 KlikQRIS MY PG sandbox. Provider-neutral generic gateway
    # settings; MY PG uses dedicated settings below. Disabled/empty
    # defaults fail closed.
    commerce_payment_gateway_enabled: bool = False
    commerce_payment_gateway_provider: str = ""
    commerce_payment_gateway_base_url: str = ""
    commerce_payment_gateway_merchant_id: str = ""
    commerce_payment_gateway_api_key: SecretStr | None = None
    commerce_payment_gateway_webhook_secret: SecretStr | None = None
    commerce_payment_gateway_sandbox_mode: bool = True

    # COM-008 KlikQRIS MY PG sandbox V1. Dedicated sandbox-only
    # credentials keep the provider contract explicit and avoid
    # overloading the earlier generic spike settings. Disabled/empty
    # defaults fail closed.
    klikqris_mypg_sandbox_enabled: bool = False
    klikqris_mypg_sandbox_base_url: str = "https://klikqris.com/api/sandbox"
    klikqris_mypg_merchant_id: str = ""
    klikqris_mypg_api_key: SecretStr | None = None
    klikqris_mypg_webhook_secret: SecretStr | None = None
    klikqris_mypg_sandbox_mode: bool = True
    klikqris_mypg_request_timeout_seconds: float = Field(
        default=10.0, ge=1.0, le=30.0
    )

    # COM-009 DOKU Checkout notification (webhook) V1. Fail closed by
    # default: the public notification endpoint rejects every request until
    # an owner enables it AND provisions the same Secret Key DOKU
    # uses to sign notifications. ``doku_notification_path`` is the optional
    # exact ``Request-Target`` path (path only) that DOKU was configured
    # with; when empty the incoming request path is used, which matches the
    # documented Request-Target definition. Set it only when a proxy rewrites
    # the path. Never store a signature or credential here.
    doku_webhook_enabled: bool = False
    doku_notification_path: str = ""
    doku_webhook_max_body_bytes: int = Field(default=65_536, ge=1_024, le=1_048_576)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
