from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.common import ApiResponse
from app.schemas.product_catalog import PublicProductCatalogData
from app.services.product_catalog_read_service import (
    get_public_product_catalog,
)


router = APIRouter(
    prefix="/catalog",
    tags=["catalog"],
)


@router.get(
    "/products/{product_slug}",
    response_model=ApiResponse[PublicProductCatalogData],
)
def product_catalog(
    product_slug: str,
    db: Session = Depends(get_db),
) -> ApiResponse[PublicProductCatalogData]:
    catalog = get_public_product_catalog(
        db,
        product_slug=product_slug,
    )

    if catalog is None:
        raise HTTPException(
            status_code=404,
            detail="Product tidak ditemukan.",
        )

    return ApiResponse(data=catalog)