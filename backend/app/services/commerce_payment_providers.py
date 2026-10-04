"""Provider-neutral payment abstraction (P05).

The commerce domain never talks to a concrete gateway. A provider only
translates a neutral :class:`PaymentProviderRequest` into a neutral
:class:`ProviderPaymentResult`. No GoPay/KlikQRIS/Midtrans, no webhook, no
secrets — provider selection is an explicit server-side code, and only
registered providers can be attached.

Test providers live under ``backend/tests`` and must never be wired as a
production provider.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True)
class PaymentProviderRequest:
    payment_reference: str
    order_reference: str
    amount: int
    currency: str
    request_id: str
    expires_at: datetime | None = None


@dataclass(frozen=True)
class ProviderPaymentResult:
    provider_payment_id: str | None
    status: str
    expires_at: datetime | None = None
    checkout_url: str | None = None
    qr_payload: str | None = None
    signature: str | None = None
    payable_amount: int | None = None


class PaymentProvider(Protocol):
    provider_code: str

    def request_payment(
        self, request: PaymentProviderRequest
    ) -> ProviderPaymentResult:
        ...


_registry: dict[str, PaymentProvider] = {}


def register_payment_provider(provider: PaymentProvider) -> None:
    """Register a provider. Duplicate codes fail closed (no silent swap)."""
    code = (provider.provider_code or "").strip()
    if not code:
        raise ValueError("provider_code tidak boleh kosong.")
    if code in _registry:
        raise ValueError(f"provider {code!r} sudah terdaftar.")
    _registry[code] = provider


def get_payment_provider(provider_code: str) -> PaymentProvider | None:
    return _registry.get((provider_code or "").strip())


def registered_provider_codes() -> tuple[str, ...]:
    return tuple(sorted(_registry))
