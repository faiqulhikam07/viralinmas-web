from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth.rbac import require_permission
from app.db.session import get_db
from app.models import AdminPermissionName, AdminUser
from app.schemas.common import ApiResponse
from app.schemas.customer import CustomerData
from app.services import customer_read_service as service


router = APIRouter(
    prefix="/customers",
    tags=["customers"],
)


def _customer_data(customer) -> CustomerData:
    return CustomerData(
        id=customer.id,
        telegram_user_id=customer.telegram_user_id,
        telegram_username=customer.telegram_username,
        email=customer.email,
        is_active=customer.is_active,
        created_at=customer.created_at,
        updated_at=customer.updated_at,
    )


@router.get(
    "",
    response_model=ApiResponse[list[CustomerData]],
)
def list_customers(
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(
        require_permission(AdminPermissionName.CUSTOMERS_READ)
    ),
):
    return ApiResponse(
        data=[
            _customer_data(customer)
            for customer in service.list_customers(db)
        ]
    )


@router.get(
    "/{customer_id}",
    response_model=ApiResponse[CustomerData],
)
def get_customer(
    customer_id: int,
    db: Session = Depends(get_db),
    current_admin: AdminUser = Depends(
        require_permission(AdminPermissionName.CUSTOMERS_READ)
    ),
):
    customer = service.get_customer(db, customer_id)
    if customer is None:
        raise HTTPException(
            status_code=404,
            detail="Customer tidak ditemukan.",
        )
    return ApiResponse(data=_customer_data(customer))
