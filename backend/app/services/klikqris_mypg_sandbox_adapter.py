"""COM-008 KlikQRIS MY PG sandbox adapter V1 (WEB domain only).

KlikQRIS MY PG sandbox adapter behind the existing provider-neutral
boundary (``commerce_payment_providers``). No Payment Bot touch, no
public webhook, no fulfillment (COM-009 stays separate).

Official MY PG sandbox contract:

- Base URL: ``https://klikqris.com/api/sandbox``
- Create: ``POST /qrisv2/create`` with headers ``x-api-key`` +
  ``id_merchant``.
  The ``order_id`` sent to MY PG is ``request.payment_reference``
  (not the internal ``order_reference``), so the canonical invariant
  ``CommercePayment.payment_reference == KlikQRIS order_id ==
  CommercePayment.provider_payment_id`` holds end-to-end.
- Status: ``GET /qrisv2/status/{merchant_id}/{order_id}`` with the
  same headers.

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


KLIKQRIS_MYPG_SANDBOX_BASE_URL = "https://klikqris.com/api/sandbox"
KLIKQRIS_MYPG_PROVIDER_CODE = "KLIKQRIS_MYPG_SANDBOX"
KLIKQRIS_MYPG_CREATE_PATH = "/qrisv2/create"

_SANDBOX_HOSTS = {"klikqris.com"}

_SUCCESS_STATUSES = {"SUCCESS", "PAID", "SETTLED"}
_PENDING_STATUSES = {"PENDING", "UNPAID", "WAITING", "CREATED", "INITIATED"}
_EXPIRED_STATUSES = {"EXPIRED", "EXPIRE", "CANCELLED", "CANCELED", "FAILED"}

_MONEY_UPPER_BOUND = 10**15


class KlikQRISMyPGAdapterError(Exception):
    pass


class KlikQRISMyPGConfigError(KlikQRISMyPGAdapterError):
    pass


class KlikQRISMyPGResponseError(KlikQRISMyPGAdapterError):
    pass


class KlikQRISMyPGTransport(Protocol):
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
class KlikQRISMyPGAdapterConfig:
    base_url: str = KLIKQRIS_MYPG_SANDBOX_BASE_URL
    merchant_id: str = ""
    api_key: SecretStr | None = None
    timeout_seconds: float = 10.0
    sandbox_mode: bool = True

    def validated(self) -> KlikQRISMyPGAdapterConfig:
        base = (self.base_url or "").strip().rstrip("/")
        if base != KLIKQRIS_MYPG_SANDBOX_BASE_URL:
            raise KlikQRISMyPGConfigError(
                "Only the official MY PG sandbox base URL is allowed."
            )
        if not self.sandbox_mode:
            raise KlikQRISMyPGConfigError(
                "Sandbox mode must stay on for this adapter."
            )
        if not (self.merchant_id or "").strip():
            raise KlikQRISMyPGConfigError("Merchant credential is not configured.")
        if not _secret_value(self.api_key):
            raise KlikQRISMyPGConfigError("API credential is not configured.")
        timeout = float(self.timeout_seconds)
        if not 1.0 <= timeout <= 30.0:
            raise KlikQRISMyPGConfigError("Timeout must be within 1..30 seconds.")
        return KlikQRISMyPGAdapterConfig(
            base_url=base,
            merchant_id=self.merchant_id.strip(),
            api_key=self.api_key,
            timeout_seconds=timeout,
            sandbox_mode=True,
        )


@dataclass
class KlikQRISMyPGCreateResult:
    provider_payment_id: str | None
    canonical_status: str
    requested_amount: int
    payable_amount: int | None
    raw_status: str
    checkout_url: str | None = None
    qr_payload: str | None = None
    signature: str | None = None
    expires_at: datetime | None = None
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class KlikQRISMyPGStatusResult:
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


def _auth_headers(config: KlikQRISMyPGAdapterConfig) -> dict[str, str]:
    return {
        "x-api-key": _secret_value(config.api_key),
        "id_merchant": config.merchant_id,
        "Content-Type": "application/json",
    }


def _safe_path_segment(value: str) -> str:
    from urllib.parse import quote
    text = (value or "").strip()
    if not text:
        raise KlikQRISMyPGResponseError("Invalid path segment.")
    encoded = quote(text, safe="")
    if not encoded or len(encoded) > 500:
        raise KlikQRISMyPGResponseError("Invalid path segment.")
    if "/" in encoded or "\\" in encoded or "%00" in encoded or ".." in encoded:
        raise KlikQRISMyPGResponseError("Invalid path segment.")
    return encoded


def _validated_checkout_url(value: str | None) -> str | None:
    checkout_url = (value or "").strip()
    if not checkout_url:
        return None
    try:
        parsed = __import__("urllib.parse", fromlist=["urlsplit"]).urlsplit(checkout_url)
    except ValueError:
        raise KlikQRISMyPGResponseError("Provider mengembalikan URL tidak valid.") from None
    if (
        parsed.scheme != "https"
        or parsed.hostname not in _SANDBOX_HOSTS
        or parsed.port not in (None, 443)
        or parsed.username
        or parsed.password
    ):
        raise KlikQRISMyPGResponseError("Provider mengembalikan URL tidak valid.")
    return checkout_url


class KlikQRISMyPGSandboxAdapter:
    """Concrete MY PG sandbox adapter (injectable transport, bounded timeout)."""

    provider_code = KLIKQRIS_MYPG_PROVIDER_CODE

    def __init__(self, config: KlikQRISMyPGAdapterConfig, transport: KlikQRISMyPGTransport) -> None:
        self._config = config.validated()
        self._transport = transport

    @property
    def config(self) -> KlikQRISMyPGAdapterConfig:
        return self._config

    def safe_config_summary(self) -> dict[str, Any]:
        return {
            "base_url": self._config.base_url,
            "merchant_ref": _redacted(self._config.merchant_id),
            "timeout_seconds": self._config.timeout_seconds,
            "sandbox_mode": True,
            "provider_code": KLIKQRIS_MYPG_PROVIDER_CODE,
        }

    def request_payment(self, request: PaymentProviderRequest) -> ProviderPaymentResult:
        created = self.create(request)
        return ProviderPaymentResult(
            provider_payment_id=created.provider_payment_id,
            status=created.canonical_status,
            expires_at=created.expires_at,
            checkout_url=created.checkout_url,
            qr_payload=created.qr_payload,
            signature=created.signature,
            payable_amount=created.payable_amount,
        )

    def create(self, request: PaymentProviderRequest) -> KlikQRISMyPGCreateResult:
        if request.amount <= 0 or request.amount > _MONEY_UPPER_BOUND:
            raise KlikQRISMyPGResponseError("Invalid server-side amount.")
        if (request.currency or "").strip().upper() != "IDR":
            raise KlikQRISMyPGResponseError("Only IDR is supported.")
        if not (request.payment_reference or "").strip():
            raise KlikQRISMyPGResponseError("Payment reference is required.")
        url = f"{self._config.base_url}{KLIKQRIS_MYPG_CREATE_PATH}"
        payload = {
            "order_id": request.payment_reference,
            "id_merchant": self._config.merchant_id,
            "amount": request.amount,
        }
        try:
            response = self._transport.post(
                url,
                headers=_auth_headers(self._config),
                payload=payload,
                timeout_seconds=self._config.timeout_seconds,
            )
        except KlikQRISMyPGAdapterError:
            raise
        except Exception as exc:
            raise KlikQRISMyPGAdapterError(
                f"Create request failed: {type(exc).__name__}"
            ) from exc
        if not isinstance(response, dict):
            raise KlikQRISMyPGResponseError("Malformed create response.")
        body = response.get("data") if isinstance(response.get("data"), dict) else response
        raw_status = str(
            _first_present(body, "status", "payment_status", "transaction_status", "state") or ""
        )
        mapped = canonical_status(raw_status)
        if mapped != "PENDING":
            raise KlikQRISMyPGResponseError(
                f"Unexpected create status: {_redacted(raw_status) or 'UNKNOWN'}"
            )
        provider_payment_id = _first_present(
            body, "order_id", "provider_order_id", "reference", "transaction_id", "id"
        )
        if provider_payment_id is None or not str(provider_payment_id).strip():
            raise KlikQRISMyPGResponseError("Provider returned missing order identity.")
        if str(provider_payment_id).strip() != str(request.payment_reference).strip():
            raise KlikQRISMyPGResponseError("Provider order identity mismatch.")
        signature = _first_present(body, "signature", "sign", "sig")
        if not signature or not str(signature).strip():
            raise KlikQRISMyPGResponseError("Provider create response missing signature.")
        payable_amount = _as_int(_first_present(body, "total_amount", "payable_amount"))
        if payable_amount is None:
            payable_amount = _as_int(_first_present(body, "amount", "nominal"))
        if payable_amount is None or not 0 < payable_amount <= _MONEY_UPPER_BOUND:
            raise KlikQRISMyPGResponseError("Invalid provider payable amount.")
        qr_payload = _first_present(body, "qris_url", "qr_string", "qr_payload", "qr_code")
        if not qr_payload or not str(qr_payload).strip():
            raise KlikQRISMyPGResponseError("Provider create response missing usable QR/payment instruction.")
        return KlikQRISMyPGCreateResult(
            provider_payment_id=str(provider_payment_id).strip(),
            canonical_status="PENDING",
            requested_amount=request.amount,
            payable_amount=payable_amount,
            raw_status=raw_status or "PENDING",
            checkout_url=_validated_checkout_url(
                _first_present(body, "direct_url", "checkout_url", "url")
            ),
            qr_payload=str(qr_payload).strip(),
            signature=str(signature).strip(),
            raw=dict(body),
        )

    def check_status(self, payment_reference: str) -> KlikQRISMyPGStatusResult:
        reference = (payment_reference or "").strip()
        if not reference:
            raise KlikQRISMyPGResponseError("Payment reference is required.")
        merchant = self._config.merchant_id
        url = (
            f"{self._config.base_url}"
            f"/qrisv2/status/{_safe_path_segment(merchant)}"
            f"/{_safe_path_segment(reference)}"
        )
        try:
            response = self._transport.get(
                url,
                headers=_auth_headers(self._config),
                timeout_seconds=self._config.timeout_seconds,
            )
        except KlikQRISMyPGAdapterError:
            raise
        except Exception as exc:
            raise KlikQRISMyPGAdapterError(
                f"Status request failed: {type(exc).__name__}"
            ) from exc
        if not isinstance(response, dict):
            raise KlikQRISMyPGResponseError("Malformed status response.")
        body = response.get("data") if isinstance(response.get("data"), dict) else response
        echoed = _first_present(body, "order_id", "provider_order_id", "reference")
        if echoed is not None and str(echoed).strip() != reference:
            raise KlikQRISMyPGResponseError("Provider order identity mismatch.")
        raw_status = str(
            _first_present(body, "status", "payment_status", "transaction_status", "state") or ""
        )
        mapped = canonical_status(raw_status)
        if mapped == "UNKNOWN":
            raise KlikQRISMyPGResponseError("Unknown provider status.")
        payable_amount = _as_int(_first_present(body, "total_amount", "payable_amount"))
        if payable_amount is None:
            payable_amount = _as_int(_first_present(body, "amount", "nominal"))
        if payable_amount is not None and not 0 < payable_amount <= _MONEY_UPPER_BOUND:
            raise KlikQRISMyPGResponseError("Invalid provider payable amount.")
        return KlikQRISMyPGStatusResult(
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
