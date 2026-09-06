from fastapi import APIRouter

from app.schemas.common import ApiResponse
from app.schemas.health import HealthData
from app.services.health_service import get_health


router = APIRouter(tags=["system"])


@router.get("/health", response_model=ApiResponse[HealthData])
def health() -> ApiResponse[HealthData]:
    return ApiResponse(data=get_health())
