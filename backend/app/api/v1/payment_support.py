from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Request,
    status,
)
from sqlalchemy.orm import Session

from app.auth.rbac import (
    require_admin_or_owner,
    require_owner,
)
from app.auth.reauth import (
    require_fresh_owner_password,
    service_payload,
)
from app.db.session import get_db
from app.models import AdminUser
from app.schemas.common import ApiResponse
from app.schemas.payment_support import (
    PaymentSupportAction,
    PaymentSupportActionData,
    PaymentSupportActionRequest,
    PaymentSupportReply,
    PaymentSupportReplyRequest,
    PaymentSupportTicketData,
    SupportTicketStatusValue,
)
from app.services.payment_support_service import (
    PaymentSupportConflictError,
    PaymentSupportTicketNotFoundError,
    close_support_ticket,
    get_support_ticket,
    list_support_tickets,
    queue_support_reply,
    reopen_support_ticket,
    serialize_support_action,
    serialize_support_ticket,
)


router = APIRouter(
    prefix="/payment/support",
    tags=["payment-support"],
)


@router.get(
    "",
    response_model=ApiResponse[
        list[PaymentSupportTicketData]
    ],
)
def read_support_tickets(
    status_filter: (
        SupportTicketStatusValue
        | None
    ) = Query(
        default=None,
        alias="status",
    ),
    q: str | None = Query(
        default=None,
        max_length=100,
    ),
    limit: int = Query(
        default=50,
        ge=1,
        le=100,
    ),
    offset: int = Query(
        default=0,
        ge=0,
    ),
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(
        require_admin_or_owner
    ),
):
    rows, total = (
        list_support_tickets(
            db,
            status_filter=(
                status_filter
            ),
            search=q,
            limit=limit,
            offset=offset,
        )
    )

    return ApiResponse(
        data=[
            serialize_support_ticket(
                row
            )
            for row in rows
        ],
        meta={
            "total": total,
            "limit": limit,
            "offset": offset,
            "telegram_api_called":
                False,
        },
    )


@router.get(
    "/{ticket_id}",
    response_model=ApiResponse[
        PaymentSupportTicketData
    ],
)
def read_support_ticket(
    ticket_id: int,
    db: Session = Depends(get_db),
    admin: AdminUser = Depends(
        require_admin_or_owner
    ),
):
    try:
        row = get_support_ticket(
            db,
            ticket_id,
        )

    except (
        PaymentSupportTicketNotFoundError
    ):
        raise HTTPException(
            status_code=(
                status.HTTP_404_NOT_FOUND
            ),
            detail=(
                "Support ticket "
                "tidak ditemukan."
            ),
        )

    return ApiResponse(
        data=serialize_support_ticket(
            row
        ),
        meta={
            "telegram_api_called":
                False,
        },
    )


def _run_support_action(operation):
    try:
        return operation()
    except PaymentSupportTicketNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Support ticket tidak ditemukan.",
        )
    except PaymentSupportConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )


@router.post(
    "/{ticket_id}/reply",
    response_model=ApiResponse[PaymentSupportActionData],
    status_code=status.HTTP_202_ACCEPTED,
)
def reply_support_ticket(
    ticket_id: int,
    payload: PaymentSupportReplyRequest,
    request: Request,
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(require_owner),
):
    require_fresh_owner_password(
        db=db,
        owner=owner,
        owner_password=payload.owner_password,
        request=request,
    )
    result = _run_support_action(
        lambda: queue_support_reply(
            db,
            owner=owner,
            ticket_id=ticket_id,
            payload=service_payload(
                payload,
                PaymentSupportReply,
            ),
        )
    )
    return ApiResponse(
        data=serialize_support_action(result),
        meta={"telegram_api_called": False},
    )


@router.post(
    "/{ticket_id}/close",
    response_model=ApiResponse[PaymentSupportActionData],
    status_code=status.HTTP_202_ACCEPTED,
)
def close_support_ticket_action(
    ticket_id: int,
    payload: PaymentSupportActionRequest,
    request: Request,
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(require_owner),
):
    require_fresh_owner_password(
        db=db,
        owner=owner,
        owner_password=payload.owner_password,
        request=request,
    )
    result = _run_support_action(
        lambda: close_support_ticket(
            db,
            owner=owner,
            ticket_id=ticket_id,
            payload=service_payload(
                payload,
                PaymentSupportAction,
            ),
        )
    )
    return ApiResponse(
        data=serialize_support_action(result),
        meta={"telegram_api_called": False},
    )


@router.post(
    "/{ticket_id}/reopen",
    response_model=ApiResponse[PaymentSupportActionData],
)
def reopen_support_ticket_action(
    ticket_id: int,
    payload: PaymentSupportActionRequest,
    request: Request,
    db: Session = Depends(get_db),
    owner: AdminUser = Depends(require_owner),
):
    require_fresh_owner_password(
        db=db,
        owner=owner,
        owner_password=payload.owner_password,
        request=request,
    )
    result = _run_support_action(
        lambda: reopen_support_ticket(
            db,
            owner=owner,
            ticket_id=ticket_id,
            payload=service_payload(
                payload,
                PaymentSupportAction,
            ),
        )
    )
    return ApiResponse(
        data=serialize_support_action(result),
        meta={"telegram_api_called": False},
    )
