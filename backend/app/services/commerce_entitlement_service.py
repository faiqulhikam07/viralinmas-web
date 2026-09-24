from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.models import CommerceOrder, RentalEntitlement, SourceDeliveryEntitlement
from app.services.rental_entitlement_service import (
    grant_paid_rental_entitlements,
)
from app.services.source_delivery_service import grant_paid_source_entitlements


@dataclass(frozen=True)
class CommerceEntitlementMaterialization:
    source_entitlements: list[SourceDeliveryEntitlement]
    rental_entitlements: list[RentalEntitlement]


def materialize_paid_commerce_entitlements(
    db: Session,
    *,
    order: CommerceOrder,
) -> CommerceEntitlementMaterialization:
    """Provider-neutral, transaction-owned fulfillment materialization."""
    return CommerceEntitlementMaterialization(
        source_entitlements=grant_paid_source_entitlements(db, order=order),
        rental_entitlements=grant_paid_rental_entitlements(db, order=order),
    )
