import os

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")

from app.models import CommercePayment
from app.services import commerce_payment_gateway as gateway
from app.services.commerce_payment_service import PaymentConflictError


def test_no_provider_secret_env_names_are_read() -> None:
    for name in gateway.REQUIRED_ENV_CONFIG_NAMES:
        assert name not in (
            "GOPAY_API_KEY",
            "GOPAY_MERCHANT_KEY",
            "KLIKQRIS_API_KEY",
            "KLIKQRIS_SECRET",
        )
        assert os.getenv(name) in (None, ""), name


def test_gopay_and_klikqris_access_not_verified() -> None:
    assert gateway.gopay_access_status() == "ACCESS NOT VERIFIED"
    assert gateway.klikqris_sandbox_status() == "ACCESS NOT VERIFIED"


def test_required_capabilities_cover_real_adapter_needs() -> None:
    assert set(gateway.REQUIRED_ADAPTER_CAPABILITIES) == {
        "create_payment",
        "check_status",
        "webhook_callback",
        "provider_reference",
        "amount",
        "expiry",
        "idempotency",
        "signature_verification",
    }


def test_status_normalization_never_invents_paid() -> None:
    assert gateway.normalize_gateway_status("paid") == "PAID"
    assert gateway.normalize_gateway_status(" pending ") == "PENDING"
    assert gateway.normalize_gateway_status("bogus-status") == "UNKNOWN"
    assert gateway.normalize_gateway_status("") == "UNKNOWN"


def test_webhook_decision_is_fail_closed() -> None:
    base = {
        "signature_valid": True,
        "reference_matches_record": True,
        "amount_matches_record": True,
        "already_processed": False,
        "payment_reference": "PAY-1",
        "provider_payment_id": "PROV-1",
        "idempotency_key": "evt-1",
    }
    accepted = gateway.decide_sandbox_webhook(**base)
    assert accepted.accept is True
    assert accepted.reason == "verified"

    assert gateway.decide_sandbox_webhook(**{**base, "signature_valid": False}).reason == "invalid-signature"
    assert gateway.decide_sandbox_webhook(**{**base, "already_processed": True}).reason == "duplicate-event"
    assert gateway.decide_sandbox_webhook(**{**base, "reference_matches_record": False}).reason == "unknown-reference"
    assert gateway.decide_sandbox_webhook(**{**base, "amount_matches_record": False}).reason == "amount-mismatch"


def test_gateway_settings_fail_closed_by_default(monkeypatch) -> None:
    from app.core.config import Settings

    for name in (
        "COMMERCE_PAYMENT_GATEWAY_ENABLED",
        "COMMERCE_PAYMENT_GATEWAY_PROVIDER",
        "COMMERCE_PAYMENT_GATEWAY_BASE_URL",
        "COMMERCE_PAYMENT_GATEWAY_MERCHANT_ID",
        "COMMERCE_PAYMENT_GATEWAY_API_KEY",
        "COMMERCE_PAYMENT_GATEWAY_WEBHOOK_SECRET",
        "COMMERCE_PAYMENT_GATEWAY_SANDBOX_MODE",
    ):
        monkeypatch.delenv(name, raising=False)
    defaults = Settings(
        DATABASE_URL="postgresql+psycopg://viralinmas@localhost:5432/viralinmas_dev",
        _env_file=None,
    )
    assert defaults.commerce_payment_gateway_enabled is False
    assert defaults.commerce_payment_gateway_provider == ""
    assert defaults.commerce_payment_gateway_base_url == ""
    assert defaults.commerce_payment_gateway_merchant_id == ""
    assert defaults.commerce_payment_gateway_api_key is None
    assert defaults.commerce_payment_gateway_webhook_secret is None
    assert defaults.commerce_payment_gateway_sandbox_mode is True


def test_commerce_payment_fk_still_order_only_and_no_paid_helper() -> None:
    fk_tables = {fk.column.table.name for fk in CommercePayment.__table__.foreign_keys}
    assert fk_tables == {"commerce_orders"}
    import app.services.commerce_payment_service as payment_service

    for name in (
        "mark_paid",
        "mark_as_paid",
        "set_paid",
        "complete_payment",
        "fulfill_payment",
        "capture_payment",
        "handle_webhook",
        "verify_webhook",
    ):
        assert not hasattr(payment_service, name), name
    assert issubclass(PaymentConflictError, Exception)
