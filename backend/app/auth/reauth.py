from typing import TypeVar

from fastapi import HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.models import AdminRole, AdminUser
from app.services.auth_service import verify_sensitive_action_password


PayloadT = TypeVar("PayloadT", bound=BaseModel)


def require_fresh_owner_password(
    *,
    db: Session,
    owner: AdminUser,
    owner_password: str,
    request: Request,
) -> None:
    """Require a fresh OWNER password for one covered sensitive mutation.

    An authenticated session alone is never sufficient for a covered action, so
    this guard is called as the first statement of the endpoint body: before any
    target lookup, state read, or side effect. That ordering keeps existence of
    the target hidden from callers whose password proof is missing or wrong.

    The guard fails closed. Only the OWNER role is accepted even if a caller
    somehow supplies a non-OWNER identity, the failure response is generic, and
    the submitted password is neither stored, logged, nor audited. Verification
    is delegated to the shared DB-backed limiter, so the existing ``reauth:*``
    throttle still applies.
    """
    if owner.role != AdminRole.OWNER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Konfirmasi password OWNER gagal.",
        )

    if verify_sensitive_action_password(
        db=db,
        admin=owner,
        password=owner_password,
        ip_address=request.client.host if request.client else None,
    ):
        return

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Konfirmasi password OWNER gagal.",
    )


def service_payload(payload: PayloadT, model: type[PayloadT]) -> PayloadT:
    """Rebuild a domain-service payload without the re-auth password field.

    Covered request schemas extend the service schema with ``owner_password``.
    Domain services must never observe that secret, so they receive a rebuilt
    instance of the plain service model instead of the request object. Only
    explicitly supplied fields are carried over so services that apply
    ``model_dump(exclude_unset=True)`` keep their original partial-update
    semantics.
    """
    return model(
        **payload.model_dump(exclude_unset=True, exclude={"owner_password"})
    )