from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Customer


def list_customers(db: Session) -> list[Customer]:
    return list(
        db.scalars(select(Customer).order_by(Customer.id)).all()
    )


def get_customer(db: Session, customer_id: int) -> Customer | None:
    return db.get(Customer, customer_id)


def get_customer_by_telegram_id(
    db: Session, telegram_user_id: int
) -> Customer | None:
    return db.scalar(
        select(Customer).where(
            Customer.telegram_user_id == telegram_user_id
        )
    )
