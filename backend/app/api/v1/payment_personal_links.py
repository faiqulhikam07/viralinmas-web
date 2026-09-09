from fastapi import (
    APIRouter,
    Depends,
    Path,
    Query,
)
from sqlalchemy.orm import Session

from app.auth.rbac import require_owner
from app.db.session import get_db
from app.models import AdminUser
from app.schemas.common import ApiResponse
from app.schemas.personal_invite_link import (
    PersonalInviteLinkData,
)
from app.services.personal_invite_link_service import (
    get_personal_links_for_user,
    serialize_personal_invite_link,
)


router = APIRouter(
    prefix="/payment/personal-links",
    tags=["payment-personal-links"],
)


@router.get(
    "/users/{user_id}",
    response_model=ApiResponse[
        list[PersonalInviteLinkData]
    ],
)
def list_user_personal_links(
    user_id: int = Path(gt=0),
    include_retired: bool = Query(
        default=True,
    ),
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(
        require_owner
    ),
):
    rows = get_personal_links_for_user(
        db,
        user_id=user_id,
        include_retired=include_retired,
    )

    return ApiResponse(
        data=[
            serialize_personal_invite_link(
                row
            )
            for row in rows
        ]
    )
