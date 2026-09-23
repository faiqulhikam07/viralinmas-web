"""COM-008 DOKU Checkout sandbox adapter V1 (WEB domain only).

The adapter implements DOKU's official non-SNAP Checkout contract behind
the existing provider-neutral commerce payment boundary.  It is deliberately
sandbox-only: production endpoints, missing credentials, malformed provider
responses, and unknown statuses all fail closed.

COM-009 remains separate.  This module does not expose a webhook endpoint,
verify notifications, or perform fulfillment.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Protocol
from urllib.parse import quote, urlsplit
from uuid import uuid4

import httpx
from pydantic import SecretStr

from app.services.commerce_payment_providers import (
    PaymentProviderRequest,
    ProviderPaymentResult,
)


DOKU_SANDBOX_BASE_URL = "https://api-sandbox.doku.com"
DOKU_CHECKOUT_SANDBOX_HOSTS = {"sandbox.doku.com", "staging.doku.com"}
DOKU_PROVIDER_CODE = "DOKU_CHECKOUT_SANDBOX"
DOKU_CREATE_PATH = "/checkout/v1/payment"
DOKU_STATUS_PATH_PREFIX = "/orders/v1/status/"

_PENDING_STATUSES = {"PENDING", "TIMEOUT", "REDIRECT"}
_PAID_STATUSES = {"SUCCESS"}
_FAILED_STATUSES = {"FAILED"}
_CANCELLED_STATUSES = {"CANCELLED", "CANCELED"}
_EXPIRED_STATUSES = {"EXPIRED"}
_MONEY_UPPER_BOUND = 10**12 - 1


class DOKUAdapterError(Exception):
    """Safe base error which never includes a provider body or credential."""


class DOKUConfigError(DOKUAdapterError):
    pass


class DOKUTransportError(DOKUAdapterError):
    pass


class DOKUResponseError(DOKUAdapterError):
    pass


class DOKUTransport(Protocol):
    def post(
        self,
        url: str,
        *,
        headers: dict[str, str],
        body: bytes,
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


class HttpxDOKUTransport:
    """Small concrete transport; request bytes are the exact signed bytes."""

    def post(
        self,
        url: str,
        *,
        headers: dict[str, str],
        body: bytes,
        timeout_seconds: float,
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            url,
            headers=headers,
            body=body,
            timeout_seconds=timeout_seconds,
        )

    def get(
        self,
        url: str,
        *,
        headers: dict[str, str],
        timeout_seconds: float,
    ) -> dict[str, Any]:
        return self._request(
            "GET",
            url,
            headers=headers,
            body=None,
            timeout_seconds=timeout_seconds,
        )

    @staticmethod
    def _request(
        method: str,
        url: str,
        *,
        headers: dict[str, str],
        body: bytes | None,
        timeout_seconds: float,
    ) -> dict[str, Any]:
        try:
            with httpx.Client(timeout=timeout_seconds) as client:
                response = client.request(method, url, headers=headers, content=body)
                response.raise_for_status()
                payload = response.json()
        except (httpx.HTTPError, json.JSONDecodeError, ValueError, TimeoutError) as exc:
            raise DOKUTransportError(
                f"DOKU sandbox request failed: {type(exc).__name__}."
            ) from None
        if not isinstance(payload, dict):
            raise DOKUTransportError("DOKU sandbox returned a non-object response.")
        return payload


def _secret_value(secret: SecretStr | str | None) -> str:
    if secret is None:
        return ""
    if isinstance(secret, SecretStr):
        return secret.get_secret_value()
    return str(secret)


def _redacted(value: str | None) -> str:
    if not value:
        return "<empty>"
    if len(value) <= 4:
        return "***"
    return f"{value[:2]}***{value[-2:]}"


@dataclass(frozen=True)
class DOKUAdapterConfig:
    base_url: str = DOKU_SANDBOX_BASE_URL
    client_id: str = ""
    secret_key: SecretStr | None = None
    timeout_seconds: float = 10.0
    payment_due_date_minutes: int = 60
    sandbox_mode: bool = True
    payment_method_types: list[str] | None = None

    def validated(self) -> DOKUAdapterConfig:
        base_url = (self.base_url or "").strip().rstrip("/")
        if base_url != DOKU_SANDBOX_BASE_URL:
            raise DOKUConfigError("Only the official DOKU sandbox base URL is allowed.")
        if not self.sandbox_mode:
            raise DOKUConfigError("DOKU sandbox mode must stay enabled.")
        client_id = (self.client_id or "").strip()
        if not client_id:
            raise DOKUConfigError("DOKU Client-Id is not configured.")
        if not _secret_value(self.secret_key):
            raise DOKUConfigError("DOKU Secret Key is not configured.")
        timeout = float(self.timeout_seconds)
        if not 1.0 <= timeout <= 30.0:
            raise DOKUConfigError("DOKU timeout must be within 1..30 seconds.")
        due_date = int(self.payment_due_date_minutes)
        if not 1 <= due_date <= 999_999:
            raise DOKUConfigError("DOKU payment due date must be within 1..999999 minutes.")
        return DOKUAdapterConfig(
            base_url=base_url,
            client_id=client_id,
            secret_key=self.secret_key,
            timeout_seconds=timeout,
            payment_due_date_minutes=due_date,
            sandbox_mode=True,
        )


@dataclass(frozen=True)
class DOKUCreateResult:
    provider_payment_id: str
    canonical_status: str
    payment_url: str
    token_id: str
    provider_expired_date: str
    expires_at: datetime | None = None


@dataclass(frozen=True)
class DOKUStatusResult:
    provider_payment_id: str
    canonical_status: str
    raw_status: str
    amount: int


def canonical_status(raw_status: str | None) -> str:
    normalized = (raw_status or "").strip().upper()
    if normalized in _PENDING_STATUSES:
        return "PENDING"
    if normalized in _PAID_STATUSES:
        return "PAID"
    if normalized in _FAILED_STATUSES:
        return "FAILED"
    if normalized in _CANCELLED_STATUSES:
        return "CANCELLED"
    if normalized in _EXPIRED_STATUSES:
        return "EXPIRED"
    return "UNKNOWN"


def serialize_json_body(payload: dict[str, Any]) -> bytes:
    """Serialize once so the digest and transmitted body cannot diverge."""
    return json.dumps(
        payload,
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=False,
    ).encode("utf-8")


def build_digest(body: bytes) -> str:
    return base64.b64encode(hashlib.sha256(body).digest()).decode("ascii")


def build_signature_component(
    *,
    client_id: str,
    request_id: str,
    request_timestamp: str,
    request_target: str,
    digest: str | None = None,
) -> str:
    components = [
        f"Client-Id:{client_id}",
        f"Request-Id:{request_id}",
        f"Request-Timestamp:{request_timestamp}",
        f"Request-Target:{request_target}",
    ]
    if digest is not None:
        components.append(f"Digest:{digest}")
    return "\n".join(components)


def sign_component(component: str, secret_key: SecretStr | str) -> str:
    signature = hmac.new(
        _secret_value(secret_key).encode("utf-8"),
        component.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    return "HMACSHA256=" + base64.b64encode(signature).decode("ascii")


def _timestamp(now: datetime) -> str:
    if now.tzinfo is None:
        raise DOKUConfigError("DOKU clock must be timezone-aware.")
    return now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _stable_request_id(*, operation: str, idempotency_key: str) -> str:
    source = f"viralinmas:doku:{operation}:{idempotency_key}".encode("utf-8")
    return hashlib.sha256(source).hexdigest()


def _headers(
    config: DOKUAdapterConfig,
    *,
    request_id: str,
    timestamp: str,
    request_target: str,
    body: bytes | None,
) -> dict[str, str]:
    digest = build_digest(body) if body is not None else None
    component = build_signature_component(
        client_id=config.client_id,
        request_id=request_id,
        request_timestamp=timestamp,
        request_target=request_target,
        digest=digest,
    )
    return {
        "Client-Id": config.client_id,
        "Request-Id": request_id,
        "Request-Timestamp": timestamp,
        "Signature": sign_component(component, config.secret_key or ""),
        "Content-Type": "application/json",
    }


def _as_positive_amount(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        amount = value
    elif isinstance(value, str) and value.strip().isdigit():
        amount = int(value.strip())
    else:
        return None
    if not 0 < amount <= _MONEY_UPPER_BOUND:
        return None
    return amount


def _validated_reference(value: str, *, field_name: str) -> str:
    reference = (value or "").strip()
    if not reference or len(reference) > 64:
        raise DOKUResponseError(f"Invalid {field_name}.")
    return reference


class DOKUCheckoutSandboxAdapter:
    provider_code = DOKU_PROVIDER_CODE

    def __init__(
        self,
        config: DOKUAdapterConfig,
        transport: DOKUTransport,
        *,
        now_factory: Callable[[], datetime] | None = None,
        request_id_factory: Callable[[], str] | None = None,
    ) -> None:
        self._config = config.validated()
        self._transport = transport
        self._now_factory = now_factory or (lambda: datetime.now(timezone.utc))
        self._request_id_factory = request_id_factory or (lambda: str(uuid4()))

    @classmethod
    def from_settings(
        cls,
        settings: Any,
        transport: DOKUTransport,
        *,
        now_factory: Callable[[], datetime] | None = None,
        request_id_factory: Callable[[], str] | None = None,
    ) -> DOKUCheckoutSandboxAdapter:
        if not bool(getattr(settings, "doku_sandbox_enabled", False)):
            raise DOKUConfigError("DOKU sandbox adapter is disabled.")
        return cls(
            DOKUAdapterConfig(
                base_url=getattr(settings, "doku_sandbox_base_url", ""),
                client_id=getattr(settings, "doku_client_id", ""),
                secret_key=getattr(settings, "doku_secret_key", None),
                timeout_seconds=getattr(settings, "doku_request_timeout_seconds", 10.0),
                payment_due_date_minutes=getattr(
                    settings, "doku_payment_due_date_minutes", 60
                ),
                sandbox_mode=getattr(settings, "doku_sandbox_mode", True),
                payment_method_types=getattr(settings, "doku_payment_method_types", None),
            ),
            transport,
            now_factory=now_factory,
            request_id_factory=request_id_factory,
        )

    def safe_config_summary(self) -> dict[str, Any]:
        return {
            "provider_code": self.provider_code,
            "base_url": self._config.base_url,
            "client_id": _redacted(self._config.client_id),
            "timeout_seconds": self._config.timeout_seconds,
            "payment_due_date_minutes": self._config.payment_due_date_minutes,
            "sandbox_mode": True,
        }

    def describe_failure(self, action: str, error: Exception) -> dict[str, Any]:
        return {
            "action": action,
            "error": type(error).__name__,
            "safe_config": self.safe_config_summary(),
        }

    def request_payment(self, request: PaymentProviderRequest) -> ProviderPaymentResult:
        result = self.create(request)
        return ProviderPaymentResult(
            provider_payment_id=result.provider_payment_id,
            status="PENDING",
            expires_at=result.expires_at,
            checkout_url=result.payment_url,
        )

    def create(self, request: PaymentProviderRequest) -> DOKUCreateResult:
        invoice_number = _validated_reference(
            request.payment_reference, field_name="payment reference"
        )
        if _as_positive_amount(request.amount) is None:
            raise DOKUResponseError("Invalid server-side amount.")
        if (request.currency or "").strip().upper() != "IDR":
            raise DOKUResponseError("Only IDR is supported.")
        if not (request.order_reference or "").strip():
            raise DOKUResponseError("Order reference is required.")
        if not (request.request_id or "").strip():
            raise DOKUResponseError("Idempotency request is required.")

        payment_object = {"payment_due_date": self._config.payment_due_date_minutes}
        if getattr(self._config, "payment_method_types", None):
            payment_object["payment_method_types"] = self._config.payment_method_types
        payload = {
            "order": {
                "amount": request.amount,
                "invoice_number": invoice_number,
                "currency": "IDR",
            },
            "payment": payment_object,
        }
        body = serialize_json_body(payload)
        timestamp = _timestamp(self._now_factory())
        request_id = _stable_request_id(
            operation="create", idempotency_key=request.request_id.strip()
        )
        headers = _headers(
            self._config,
            request_id=request_id,
            timestamp=timestamp,
            request_target=DOKU_CREATE_PATH,
            body=body,
        )
        try:
            response = self._transport.post(
                f"{self._config.base_url}{DOKU_CREATE_PATH}",
                headers=headers,
                body=body,
                timeout_seconds=self._config.timeout_seconds,
            )
        except DOKUAdapterError:
            raise
        except Exception as exc:
            raise DOKUTransportError(
                f"DOKU create request failed: {type(exc).__name__}."
            ) from None
        return self._parse_create_response(
            response,
            request=request,
            invoice_number=invoice_number,
        )

    def _parse_create_response(
        self,
        response: dict[str, Any],
        *,
        request: PaymentProviderRequest,
        invoice_number: str,
    ) -> DOKUCreateResult:
        if not isinstance(response, dict):
            raise DOKUResponseError("Malformed DOKU create response.")
        messages = response.get("message")
        body = response.get("response")
        if (
            not isinstance(messages, list)
            or "SUCCESS" not in messages
            or not isinstance(body, dict)
        ):
            raise DOKUResponseError("DOKU create response was not successful.")
        order = body.get("order")
        payment = body.get("payment")
        if not isinstance(order, dict) or not isinstance(payment, dict):
            raise DOKUResponseError("Malformed DOKU create response.")
        if str(order.get("invoice_number") or "").strip() != invoice_number:
            raise DOKUResponseError("DOKU invoice identity mismatch.")
        if _as_positive_amount(order.get("amount")) != request.amount:
            raise DOKUResponseError("DOKU amount mismatch.")
        if str(order.get("currency") or "IDR").upper() != "IDR":
            raise DOKUResponseError("DOKU currency mismatch.")
        transaction = body.get("transaction")
        if isinstance(transaction, dict):
            returned_status = canonical_status(str(transaction.get("status") or ""))
            if returned_status != "PENDING":
                raise DOKUResponseError("Unexpected payment state in create response.")

        token_id = str(payment.get("token_id") or "").strip()
        payment_url = str(payment.get("url") or "").strip()
        expired_date = str(payment.get("expired_date") or "").strip()
        parsed_url = urlsplit(payment_url)
        if (
            not token_id
            or parsed_url.scheme != "https"
            or parsed_url.hostname not in DOKU_CHECKOUT_SANDBOX_HOSTS
            or not expired_date.isdigit()
            or len(expired_date) != 14
        ):
            raise DOKUResponseError("Malformed DOKU checkout details.")
        return DOKUCreateResult(
            provider_payment_id=invoice_number,
            canonical_status="PENDING",
            payment_url=payment_url,
            token_id=token_id,
            provider_expired_date=expired_date,
            expires_at=request.expires_at,
        )

    def check_status(
        self,
        invoice_number: str,
        *,
        expected_amount: int,
    ) -> DOKUStatusResult:
        invoice = _validated_reference(invoice_number, field_name="invoice number")
        if _as_positive_amount(expected_amount) is None:
            raise DOKUResponseError("Invalid expected amount.")
        encoded_invoice = quote(invoice, safe="")
        request_target = f"{DOKU_STATUS_PATH_PREFIX}{encoded_invoice}"
        timestamp = _timestamp(self._now_factory())
        status_request_id = (self._request_id_factory() or "").strip()
        if not status_request_id or len(status_request_id) > 128:
            raise DOKUConfigError("DOKU status Request-Id factory returned an invalid value.")
        headers = _headers(
            self._config,
            request_id=status_request_id,
            timestamp=timestamp,
            request_target=request_target,
            body=None,
        )
        try:
            response = self._transport.get(
                f"{self._config.base_url}{request_target}",
                headers=headers,
                timeout_seconds=self._config.timeout_seconds,
            )
        except DOKUAdapterError:
            raise
        except Exception as exc:
            raise DOKUTransportError(
                f"DOKU status request failed: {type(exc).__name__}."
            ) from None
        if not isinstance(response, dict):
            raise DOKUResponseError("Malformed DOKU status response.")
        order = response.get("order")
        transaction = response.get("transaction")
        if not isinstance(order, dict) or not isinstance(transaction, dict):
            raise DOKUResponseError("Malformed DOKU status response.")
        if str(order.get("invoice_number") or "").strip() != invoice:
            raise DOKUResponseError("DOKU invoice identity mismatch.")
        amount = _as_positive_amount(order.get("amount"))
        if amount != expected_amount:
            raise DOKUResponseError("DOKU amount mismatch.")
        if str(order.get("currency") or "IDR").strip().upper() != "IDR":
            raise DOKUResponseError("DOKU currency mismatch.")
        raw_status = str(transaction.get("status") or "").strip().upper()
        mapped = canonical_status(raw_status)
        if mapped == "UNKNOWN":
            raise DOKUResponseError("Unknown DOKU transaction status.")
        return DOKUStatusResult(
            provider_payment_id=invoice,
            canonical_status=mapped,
            raw_status=raw_status,
            amount=amount,
        )
