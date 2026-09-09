from sqlalchemy import (
    String,
    cast,
    func,
    or_,
    select,
)
from sqlalchemy.orm import Session

from app.models import PaymentSupportTicket
from app.schemas.payment_support import (
    PaymentSupportTicketData,
)


class PaymentSupportTicketNotFoundError(
    Exception
):
    pass


def normalize_support_search(
    value: str | None,
) -> str | None:
    if value is None:
        return None

    clean = value.strip()

    return clean or None


def serialize_support_ticket(
    row: PaymentSupportTicket,
) -> PaymentSupportTicketData:
    return PaymentSupportTicketData(
        id=row.id,
        user_id=row.user_id,
        first_name=row.first_name,
        username=row.username,
        topic=row.topic,
        message=row.message,
        status=row.status,
        created_at=row.created_at,
        replied_at=row.replied_at,
        updated_at=row.updated_at,
        legacy_owner_message_count=len(
            row.legacy_owner_message_refs
            or []
        ),
    )


def build_support_ticket_filters(
    *,
    status_filter: str | None,
    search: str | None,
):
    filters = []

    if status_filter:
        filters.append(
            PaymentSupportTicket.status
            == status_filter
        )

    clean_search = (
        normalize_support_search(
            search
        )
    )

    if clean_search:
        pattern = (
            f"%{clean_search}%"
        )

        filters.append(
            or_(
                cast(
                    PaymentSupportTicket.user_id,
                    String,
                ).ilike(pattern),
                PaymentSupportTicket.first_name.ilike(
                    pattern
                ),
                func.coalesce(
                    PaymentSupportTicket.username,
                    "",
                ).ilike(pattern),
                PaymentSupportTicket.topic.ilike(
                    pattern
                ),
                PaymentSupportTicket.message.ilike(
                    pattern
                ),
            )
        )

    return filters


def build_support_ticket_query(
    *,
    status_filter: str | None = None,
    search: str | None = None,
):
    filters = (
        build_support_ticket_filters(
            status_filter=status_filter,
            search=search,
        )
    )

    return (
        select(
            PaymentSupportTicket
        )
        .where(*filters)
        .order_by(
            PaymentSupportTicket.created_at.desc(),
            PaymentSupportTicket.id.desc(),
        )
    )


def list_support_tickets(
    db: Session,
    *,
    status_filter: str | None,
    search: str | None,
    limit: int,
    offset: int,
) -> tuple[
    list[PaymentSupportTicket],
    int,
]:
    filters = (
        build_support_ticket_filters(
            status_filter=status_filter,
            search=search,
        )
    )

    total = db.scalar(
        select(
            func.count()
        )
        .select_from(
            PaymentSupportTicket
        )
        .where(*filters)
    )

    rows = list(
        db.scalars(
            select(
                PaymentSupportTicket
            )
            .where(*filters)
            .order_by(
                PaymentSupportTicket.created_at.desc(),
                PaymentSupportTicket.id.desc(),
            )
            .limit(limit)
            .offset(offset)
        ).all()
    )

    return rows, int(
        total or 0
    )


def get_support_ticket(
    db: Session,
    ticket_id: int,
) -> PaymentSupportTicket:
    row = db.get(
        PaymentSupportTicket,
        ticket_id,
    )

    if row is None:
        raise (
            PaymentSupportTicketNotFoundError()
        )

    return row
