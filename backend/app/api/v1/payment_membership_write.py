from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    status,
)
from sqlalchemy.orm import Session

from app.auth.rbac import require_owner
from app.auth.reauth import require_fresh_owner_password
from app.db.session import get_db
from app.models import AdminUser
from app.schemas.common import ApiResponse
from app.schemas.payment_membership_write import (
    MembershipRestoreRequest,
    MembershipRestoreResult,
    MembershipRevokeRequest,
    MembershipRevokeResult,
)
from app.services.payment_membership_write_service import (
    GroupIdMissingError,
    NothingToRestoreError,
    NothingToRevokeError,
    PackageNotFoundError,
    RestoreBlockedError,
    UserBlockedError,
    restore_membership,
    revoke_membership,
)


router = APIRouter(
    prefix="/payment/memberships",
    tags=[
        "payment-membership-management"
    ],
)



@router.post(
    "/{user_id}/packages/{package_id}/revoke",
    response_model=ApiResponse[
        MembershipRevokeResult
    ],
)
def revoke_user_membership(
    user_id: int,
    package_id: int,
    payload: MembershipRevokeRequest,
    request: Request,
    db: Session = Depends(
        get_db
    ),
    owner: AdminUser = Depends(
        require_owner
    ),
):
    require_fresh_owner_password(
        db=db,
        owner=owner,
        owner_password=payload.owner_password,
        request=request,
    )
    try:
        result = revoke_membership(
            db=db,
            owner=owner,
            user_id=user_id,
            package_id=package_id,
            payload=payload,
        )

    except PackageNotFoundError:
        raise HTTPException(
            status_code=404,
            detail=(
                "Paket VIP tidak ditemukan."
            ),
        )

    except NothingToRevokeError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Tidak ada entitlement aktif "
                "atau member link aktif yang "
                "dapat direvoke."
            ),
        )

    except GroupIdMissingError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )

    return ApiResponse(
        data=MembershipRevokeResult(
            **result
        )
    )


@router.post(
    "/{user_id}/packages/{package_id}/restore",
    response_model=ApiResponse[
        MembershipRestoreResult
    ],
)
def restore_user_membership(
    user_id: int,
    package_id: int,
    payload: MembershipRestoreRequest,
    request: Request,
    db: Session = Depends(
        get_db
    ),
    owner: AdminUser = Depends(
        require_owner
    ),
):
    require_fresh_owner_password(
        db=db,
        owner=owner,
        owner_password=payload.owner_password,
        request=request,
    )
    try:
        result = restore_membership(
            db=db,
            owner=owner,
            user_id=user_id,
            package_id=package_id,
            payload=payload,
        )

    except PackageNotFoundError:
        raise HTTPException(
            status_code=404,
            detail=(
                "Paket VIP tidak ditemukan."
            ),
        )

    except NothingToRestoreError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Tidak ada entitlement revoked "
                "atau member link Dihapus yang "
                "dapat direstore."
            ),
        )

    except RestoreBlockedError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )

    except UserBlockedError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )

    except GroupIdMissingError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )

    return ApiResponse(
        data=MembershipRestoreResult(
            **result
        )
    )
