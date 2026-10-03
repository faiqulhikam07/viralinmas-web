from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    status,
)
from sqlalchemy.orm import Session

from app.auth.rbac import require_owner
from app.auth.reauth import (
    require_fresh_owner_password,
    service_payload,
)
from app.db.session import get_db
from app.models import AdminUser
from app.schemas.broadcast_templates import (
    BroadcastTemplateCreate,
    BroadcastTemplateData,
    BroadcastTemplateUpdate,
    BroadcastTemplateUpdateRequest,
)
from app.schemas.common import ApiResponse
from app.services.broadcast_templates_service import (
    BroadcastTemplateNotFoundError,
    create_broadcast_template,
    get_broadcast_template,
    list_broadcast_templates,
    serialize_broadcast_template,
    update_broadcast_template,
)


router = APIRouter(
    prefix="/payment/broadcast/templates",
    tags=["payment-broadcast-templates"],
)


@router.get(
    "",
    response_model=ApiResponse[
        list[BroadcastTemplateData]
    ],
)
def read_broadcast_templates(
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(
        require_owner
    ),
):
    rows = list_broadcast_templates(
        db
    )

    return ApiResponse(
        data=[
            serialize_broadcast_template(
                row
            )
            for row in rows
        ]
    )


@router.post(
    "",
    response_model=ApiResponse[
        BroadcastTemplateData
    ],
    status_code=(
        status.HTTP_201_CREATED
    ),
)
def create_template(
    payload: BroadcastTemplateCreate,
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(
        require_owner
    ),
):
    row = create_broadcast_template(
        db=db,
        owner=owner,
        payload=payload,
    )

    return ApiResponse(
        data=(
            serialize_broadcast_template(
                row
            )
        )
    )


@router.put(
    "/{template_id}",
    response_model=ApiResponse[
        BroadcastTemplateData
    ],
)
def replace_template(
    template_id: int,
    payload: BroadcastTemplateUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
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
        row = get_broadcast_template(
            db,
            template_id,
        )

    except (
        BroadcastTemplateNotFoundError
    ):
        raise HTTPException(
            status_code=(
                status.HTTP_404_NOT_FOUND
            ),
            detail=(
                "Broadcast template "
                "tidak ditemukan."
            ),
        )

    row, changed_fields = (
        update_broadcast_template(
            db=db,
            owner=owner,
            template=row,
            payload=service_payload(
                payload,
                BroadcastTemplateUpdate,
            ),
        )
    )

    return ApiResponse(
        data=(
            serialize_broadcast_template(
                row
            )
        ),
        meta={
            "changed_fields":
                changed_fields,
        },
    )
