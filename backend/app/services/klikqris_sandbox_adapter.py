"""COM-008 KlikQRIS sandbox adapter V1 (WEB domain only).

Real sandbox adapter behind the existing provider-neutral boundary
(``commerce_payment_providers``). No Payment Bot touch, no public
webhook, no fulfillment (COM-009 stays separate).

Official sandbox contract used (per task; do not invent fields):

- Base URL: ``https://klikqris.com/api/sandbox``
- Create: ``POST /qris/create`` with headers ``x-api-key`` +
  ``id_merchant``.
- Status: ``GET /qris/status/{order_id}`` with the same headers.

Security rules:

- Sandbox-only: production base URL is refused; adapter refuses to run
  unless sandbox mode is on and the base URL is the official sandbox.
- Secrets are ``SecretStr``/environment based; helpers never log or
  return raw credential values.
- ``requested_amount`` always comes from the server-side
  ``PaymentProviderRequest``. Provider ``total_amount`` (unique-code
  adjusted payable amount) is stored/displayed as the amount to pay and
  is NOT treated as fraud on its own; only ``order_id`` + verified
  provider response decide identity.
- PAID is only produced from a verified provider status response
  (``SUCCESS``/``PAID``); unknown/malformed fails closed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Protocol

from pydantic import SecretStr

from app.services.commerce_payment_providers import (
    PaymentProviderRequest,
    ProviderPaymentResult,
)


KLIKQRIS_SANDBOX_BASE_URL = "https://klikqris.com/api/sandbox"
KLIKQRIS_PROVIDER_CODE = "KLIKQRIS_SANDBOX"
KLIKQRIS_CREATE_PATH = "/qris/create"
KLIKQRIS_STATUS_PATH_PREFIX = "/qris/status/"

_SUCCESS_STATUSES = {"SUCCESS", "PAID", "SETTLED"}
_PENDING_STATUSES = {"PENDING", "UNPAID", "WAITING", "CREATED", "INITIATED"}
_EXPIRED_STATUSES = {"EXPIRED", "EXPIRE", "CANCELLED", "CANCELED", "FAILED"}

_MONEY_UPPER_BOUND = 10**15


class KlikQRISAdapterError(Exception):
    pass


class KlikQRISConfigError(KlikQRISAdapterError):
    pass


class KlikQRISResponseError(KlikQRISAdapterError):
    pass


class KlikQRISTransport(Protocol):
    def post(
        self,
        url: str,
        *,
        headers: dict[str, str],
        payload: dict[str, Any],
        timeout_seconds: float,
    ) -> dict[str, Any]:
        ...

    def get(
        self,
        url: str,
        *,
        headers: dict[str, str],
        timeout_seconds: float,
    ) -> dict[str, Any]:
        ...


def _secret_value(secret: SecretStr | str | None) -> str:
    if secret is None:
        return ""
    if hasattr(secret, "get_secret_value"):
        return secret.get_secret_value()  # type: ignore[no-any-return]
    return str(secret)


def _redacted(value: str | None) -> str:
    if not value:
        return "<empty>"
    text = str(value)
    if len(text) <= 4:
        return "***"
    return f"{text[:2]}***{text[-2:]}"


@dataclass(frozen=True)
class KlikQRISAdapterConfig:
    base_url: str = KLIKQRIS_SANDBOX_BASE_URL
    merchant_id: str = ""
    api_key: SecretStr | None = None
    timeout_seconds: float = 10.0
    sandbox_mode: bool = True

    def validated(self) -> KlikQRISAdapterConfig:
        base = (self.base_url or "").strip().rstrip("/")
        if base != KLIKQRIS_SANDBOX_BASE_URL:
            raise KlikQRISConfigError("Only the official sandbox base URL is allowed.")
        if not self.sandbox_mode:
            raise KlikQRISConfigError("Sandbox mode must stay on for this adapter.")
        if not (self.merchant_id or "").strip():
            raise KlikQRISConfigError("Merchant credential is not configured.")
        if not _secret_value(self.api_key):
            raise KlikQRISConfigError("API credential is not configured.")
        timeout = float(self.timeout_seconds)
        if not 1.0 <= timeout <= 30.0:
            raise KlikQRISConfigError("Timeout must be within 1..30 seconds.")
        return KlikQRISAdapterConfig(
            base_url=base,
            merchant_id=self.merchant_id.strip(),
            api_key=self.api_key,
            timeout_seconds=timeout,
            sandbox_mode=True,
        )


@dataclass
class KlikQRISCreateResult:
    provider_payment_id: str | None
    canonical_status: str
    requested_amount: int
    payable_amount: int | None
    raw_status: str
    qr_payload: str | None = None
    expires_at: datetime | None = None
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class KlikQRISStatusResult:
    provider_payment_id: str | None
    canonical_status: str
    raw_status: str
    payable_amount: int | None = None
    raw: dict[str, Any] = field(default_factory=dict)


def canonical_status(raw_status: str | None) -> str:
    normalized = (raw_status or "").strip().upper()
    if normalized in _SUCCESS_STATUSES:
        return "PAID"
    if normalized in _PENDING_STATUSES:
        return "PENDING"
    if normalized in _EXPIRED_STATUSES:
        return "EXPIRED"
    return "UNKNOWN"


def _as_int(value: Any) -> int | None:
    # Real sandbox returns decimal strings ("15000.00", "15669.00").
    # Parse as IDR rupiah: fractional part must be .00 (no sen fraud).
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if not value.is_integer():
            return None
        return int(value)
    if isinstance(value, str):
        text = value.strip().replace(",", "")
        if not text:
            return None
        try:
            if "." in text:
                whole, _, frac = text.partition(".")
                if not whole.isdigit() or not frac.isdigit():
                    return None
                if int(frac) != 0:
                    return None
                return int(whole)
            if not text.isdigit():
                return None
            return int(text)
        except ValueError:
            return None
    return None


def _first_present(payload: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        if key in payload and payload[key] not in (None, ""):
            return payload[key]
    lowered = {str(key).lower(): val for key, val in payload.items()}
    for key in keys:
        val = lowered.get(key.lower())
        if val not in (None, ""):
            return val
    return None


def _auth_headers(config: KlikQRISAdapterConfig) -> dict[str, str]:
    return {
        "x-api-key": _secret_value(config.api_key),
        "id_merchant": config.merchant_id,
        "Content-Type": "application/json",
    }


def _safe_context(
    config: KlikQRISAdapterConfig, *, order_id: str, extra: dict[str, Any] | None = None
) -> dict[str, Any]:
    context: dict[str, Any] = {
        "base_url": config.base_url,
        "merchant_ref": _redacted(config.merchant_id),
        "order_id": order_id,
        "timeout_seconds": config.timeout_seconds,
        "sandbox_mode": True,
    }
    if extra:
        context.update(extra)
    return context


class KlikQRISSandboxAdapter:
    """Concrete sandbox adapter (injectable transport, bounded timeout)."""

    provider_code = KLIKQRIS_PROVIDER_CODE

    def __init__(self, config: KlikQRISAdapterConfig, transport: KlikQRISTransport) -> None:
        self._config = config.validated()
        self._transport = transport

    @property
    def config(self) -> KlikQRISAdapterConfig:
        return self._config

    def safe_config_summary(self) -> dict[str, Any]:
        return {
            "base_url": self._config.base_url,
            "merchant_ref": _redacted(self._config.merchant_id),
            "timeout_seconds": self._config.timeout_seconds,
            "sandbox_mode": True,
            "provider_code": KLIKQRIS_PROVIDER_CODE,
        }

    def request_payment(self, request: PaymentProviderRequest) -> ProviderPaymentResult:
        created = self.create(request)
        return ProviderPaymentResult(
            provider_payment_id=created.provider_payment_id,
            status=created.canonical_status,
            expires_at=created.expires_at,
        )

    def create(self, request: PaymentProviderRequest) -> KlikQRISCreateResult:
        if request.amount <= 0 or request.amount > _MONEY_UPPER_BOUND:
            raise KlikQRISResponseError("Invalid server-side amount.")
        if (request.currency or "").strip().upper() != "IDR":
            raise KlikQRISResponseError("Only IDR is supported.")
        if not (request.order_reference or "").strip():
            raise KlikQRISResponseError("Order reference is required.")
        url = f"{self._config.base_url}{KLIKQRIS_CREATE_PATH}"
        # Real sandbox contract (verified 2026-09-22): create accepts ONLY
        # order_id + amount. Extra currency/request_id fields trigger HTTP
        # 422 Validation Error, so they must NOT be sent.
        payload = {
            "order_id": request.order_reference,
            "amount": request.amount,
        }
        try:
            response = self._transport.post(
                url,
                headers=_auth_headers(self._config),
                payload=payload,
                timeout_seconds=self._config.timeout_seconds,
            )
        except KlikQRISAdapterError:
            raise
        except Exception as exc:
            raise KlikQRISAdapterError(f"Create request failed: {type(exc).__name__}") from exc
        if not isinstance(response, dict):
            raise KlikQRISResponseError("Malformed create response.")
        # Real sandbox envelope (verified 2026-09-22): transaction fields
        # live under ``data``; top-level ``status`` is a boolean success
        # flag, NOT the payment status. Unwrap first, then read status.
        body = response.get("data") if isinstance(response.get("data"), dict) else response
        raw_status = str(
            _first_present(body, "status", "payment_status", "transaction_status", "state") or ""
        )
        mapped = canonical_status(raw_status)
        if mapped != "PENDING":
            raise KlikQRISResponseError(
                f"Unexpected create status: {_redacted(raw_status) or 'UNKNOWN'}"
            )
        provider_payment_id = _first_present(
            body, "order_id", "provider_order_id", "reference", "transaction_id", "id"
        )
        if provider_payment_id is not None and str(provider_payment_id).strip() != str(
            request.order_reference
        ).strip():
            raise KlikQRISResponseError("Provider order identity mismatch.")
        payable_amount = _as_int(_first_present(body, "total_amount", "payable_amount"))
        if payable_amount is None:
            payable_amount = _as_int(_first_present(body, "amount", "nominal"))
        if payable_amount is not None and not 0 < payable_amount <= _MONEY_UPPER_BOUND:
            raise KlikQRISResponseError("Invalid provider payable amount.")
        return KlikQRISCreateResult(
            provider_payment_id=str(provider_payment_id).strip()
            if provider_payment_id is not None
            else str(request.order_reference),
            canonical_status="PENDING",
            requested_amount=request.amount,
            payable_amount=payable_amount,
            raw_status=raw_status or "PENDING",
            qr_payload=_first_present(
                body,
                "qr_string",
                "qr_payload",
                "qr_code",
                "qris_data",
                "qris_url",
                "qris_image",
            ),
            raw=dict(body),
        )

    def check_status(self, order_id: str) -> KlikQRISStatusResult:
        reference = (order_id or "").strip()
        if not reference:
            raise KlikQRISResponseError("Order reference is required.")
        url = f"{self._config.base_url}{KLIKQRIS_STATUS_PATH_PREFIX}{reference}"
        try:
            response = self._transport.get(
                url,
                headers=_auth_headers(self._config),
                timeout_seconds=self._config.timeout_seconds,
            )
        except KlikQRISAdapterError:
            raise
        except Exception as exc:
            raise KlikQRISAdapterError(f"Status request failed: {type(exc).__name__}") from exc
        if not isinstance(response, dict):
            raise KlikQRISResponseError("Malformed status response.")
        # Same ``data`` envelope as create (verified 2026-09-22).
        body = response.get("data") if isinstance(response.get("data"), dict) else response
        echoed = _first_present(body, "order_id", "provider_order_id", "reference")
        if echoed is not None and str(echoed).strip() != reference:
            raise KlikQRISResponseError("Provider order identity mismatch.")
        raw_status = str(
            _first_present(body, "status", "payment_status", "transaction_status", "state") or ""
        )
        mapped = canonical_status(raw_status)
        if mapped == "UNKNOWN":
            raise KlikQRISResponseError("Unknown provider status.")
        payable_amount = _as_int(_first_present(body, "total_amount", "payable_amount"))
        if payable_amount is None:
            payable_amount = _as_int(_first_present(body, "amount", "nominal"))
        if payable_amount is not None and not 0 < payable_amount <= _MONEY_UPPER_BOUND:
            raise KlikQRISResponseError("Invalid provider payable amount.")
        return KlikQRISStatusResult(
            provider_payment_id=str(echoed).strip() if echoed is not None else reference,
            canonical_status=mapped,
            raw_status=raw_status,
            payable_amount=payable_amount,
            raw=dict(body),
        )

    def describe_failure(self, action: str, error: Exception) -> dict[str, Any]:
        return {
            "action": action,
            "error": type(error).__name__,
            "safe_config": self.safe_config_summary(),
        }
