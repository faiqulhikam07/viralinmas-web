from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
)

from sqlalchemy.orm import Session

from app.auth.rbac import (
    require_owner,
)

from app.db.session import (
    get_db,
)

from app.models import (
    AdminUser,
)

from app.schemas.common import (
    ApiResponse,
)

from app.schemas.telegram_health import (
    TelegramHealthData,
)

from app.services.telegram_api_client import (
    TelegramApiError,
)

from app.services.telegram_health_service import (
    check_payment_telegram_health,
)


router = APIRouter(
    prefix="/telegram-health",
    tags=["telegram-health"],
)


@router.get(
    "/payment",
    response_model=ApiResponse[
        TelegramHealthData
    ],
)
def payment_telegram_health(
    chat_id: int | None = Query(
        default=None
    ),
    db: Session = Depends(
        get_db
    ),
    owner: AdminUser = Depends(
        require_owner
    ),
):
    try:
        result = (
            check_payment_telegram_health(
                db=db,
                chat_id=chat_id,
            )
        )

    except TelegramApiError as exc:
        raise HTTPException(
            status_code=502,
            detail=str(
                exc
            ),
        )

    return ApiResponse(
        data=result
    )