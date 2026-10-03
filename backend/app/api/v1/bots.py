import hmac

from fastapi import (
    APIRouter,
    Depends,
    Header,
    HTTPException,
    Request,
    status,
)
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.rbac import require_owner, require_permission
from app.auth.reauth import require_fresh_owner_password, service_payload
from app.core.config import settings
from app.db.session import get_db
from app.models import (
    AdminPermissionName,
    AdminUser,
    AuditLog,
    BotRegistry,
    BotStatus,
)
from app.schemas.bot_registry import (
    BotHeartbeat,
    BotMonitoringSummary,
    BotRegistryCreate,
    BotRegistryCreateRequest,
    BotRegistryData,
    BotRegistryUpdate,
    BotRegistryUpdateRequest,
)
from app.schemas.common import ApiResponse
from app.services.bot_registry_service import (
    create_bot,
    effective_bot_status,
    heartbeat_bot,
    list_bots,
    monitoring_summary,
    update_bot,
)

router = APIRouter(
    prefix="/bots",
    tags=["bots"],
)

_INVALID_HEARTBEAT_SECRETS = frozenset({"", "change-me-heartbeat"})


def _require_heartbeat_secret(supplied_secret: str | None) -> None:
    configured_secret = settings.bot_heartbeat_secret.strip()
    if configured_secret in _INVALID_HEARTBEAT_SECRETS:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Heartbeat authentication is not configured.",
        )
    if supplied_secret is None or not hmac.compare_digest(
        configured_secret,
        supplied_secret,
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Heartbeat secret tidak valid.",
        )


def _to_data(bot: BotRegistry) -> BotRegistryData:
    return BotRegistryData(
        id=bot.id,
        bot_key=bot.bot_key,
        name=bot.name,
        bot_type=bot.bot_type.value,
        telegram_bot_id=bot.telegram_bot_id,
        username=bot.username,
        status=effective_bot_status(bot).value,
        is_active=bot.is_active,
        last_seen_at=bot.last_seen_at,
        created_at=bot.created_at,
        updated_at=bot.updated_at,
    )


@router.get("", response_model=ApiResponse[list[BotRegistryData]])
def get_bots(
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(
        require_permission(AdminPermissionName.BOTS_READ)
    ),
) -> ApiResponse[list[BotRegistryData]]:
    bots = list_bots(db)

    return ApiResponse(
        data=[_to_data(bot) for bot in bots]
    )


@router.post(
    "",
    response_model=ApiResponse[BotRegistryData],
    status_code=status.HTTP_201_CREATED,
)
def add_bot(
    payload: BotRegistryCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_owner),
) -> ApiResponse[BotRegistryData]:
    require_fresh_owner_password(
        db=db,
        owner=current_admin,
        owner_password=payload.owner_password,
        request=request,
    )
    try:
        bot = create_bot(
            db,
            service_payload(payload, BotRegistryCreate),
        )
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="bot_key atau telegram_bot_id sudah digunakan.",
        )

    audit_log = AuditLog(
        admin_user_id=current_admin.id,
        action="bot_registry.create",
        resource_type="bot_registry",
        resource_id=str(bot.id),
        description=f"Bot registry dibuat: {bot.bot_key}",
    )

    db.add(audit_log)
    db.commit()

    return ApiResponse(
        data=_to_data(bot)
    )


@router.patch("/{bot_id}", response_model=ApiResponse[BotRegistryData])
def edit_bot(
    bot_id: int,
    payload: BotRegistryUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(require_owner),
) -> ApiResponse[BotRegistryData]:
    require_fresh_owner_password(
        db=db,
        owner=current_admin,
        owner_password=payload.owner_password,
        request=request,
    )

    bot = db.get(BotRegistry, bot_id)
    if not bot:
        raise HTTPException(status_code=404, detail="Bot tidak ditemukan.")

    try:
        bot = update_bot(
            db,
            bot,
            service_payload(payload, BotRegistryUpdate),
        )
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="telegram_bot_id sudah digunakan.")

    db.add(
        AuditLog(
            admin_user_id=current_admin.id,
            action="bot_registry.update",
            resource_type="bot_registry",
            resource_id=str(bot.id),
            description=f"Bot registry diperbarui: {bot.bot_key}",
        )
    )
    db.commit()
    return ApiResponse(data=_to_data(bot))


@router.get("/monitoring/summary", response_model=ApiResponse[BotMonitoringSummary])
def bot_summary(
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(
        require_permission(AdminPermissionName.BOTS_READ)
    ),
) -> ApiResponse[BotMonitoringSummary]:
    return ApiResponse(data=monitoring_summary(db))


@router.get("/{bot_id}", response_model=ApiResponse[BotRegistryData])
def get_bot(
    bot_id: int,
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(
        require_permission(AdminPermissionName.BOTS_READ)
    ),
) -> ApiResponse[BotRegistryData]:
    bot = db.get(BotRegistry, bot_id)
    if not bot:
        raise HTTPException(status_code=404, detail="Bot tidak ditemukan.")
    return ApiResponse(data=_to_data(bot))


@router.post(
    "/{bot_key}/heartbeat",
    response_model=ApiResponse[BotRegistryData],
)
def heartbeat(
    bot_key: str,
    payload: BotHeartbeat,
    x_heartbeat_secret: str | None = Header(
        default=None,
        alias="X-Heartbeat-Secret",
    ),
    db: Session = Depends(get_db),
) -> ApiResponse[BotRegistryData]:
    _require_heartbeat_secret(x_heartbeat_secret)

    bot = db.scalar(select(BotRegistry).where(BotRegistry.bot_key == bot_key))
    if not bot:
        raise HTTPException(status_code=404, detail="Bot tidak ditemukan.")

    bot = heartbeat_bot(db, bot, BotStatus(payload.status))
    return ApiResponse(data=_to_data(bot))
