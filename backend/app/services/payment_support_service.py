from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import (
    String,
    cast,
    func,
    or_,
    select,
)
from sqlalchemy.orm import Session

from app.models import PaymentSupportTicket
from app.models import AdminUser, AuditLog, TelegramAction
from app.schemas.payment_support import (
    PaymentSupportActionData,
    PaymentSupportActionRequest,
    PaymentSupportReplyRequest,
    PaymentSupportTicketData,
    PaymentSupportTelegramActionData,
)
from app.core.config import settings
from app.services.telegram_action_service import enqueue_telegram_action


SUPPORT_ACTION_TYPES = {
    "payment_support_reply",
    "payment_support_close",
}


class PaymentSupportTicketNotFoundError(
    Exception
):
    pass


class PaymentSupportConflictError(Exception):
    pass


@dataclass(frozen=True)
class SupportActionResult:
    ticket: PaymentSupportTicket
    action: TelegramAction | None
    replayed: bool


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


def serialize_support_action(
    result: SupportActionResult,
) -> PaymentSupportActionData:
    action = result.action
    action_data = None
    if action is not None:
        action_data = PaymentSupportTelegramActionData(
            id=action.id,
            action_type=action.action_type,
            status=action.status,
            user_id=action.user_id,
            chat_id=action.chat_id,
            idempotency_key=action.idempotency_key,
            payload=dict(action.payload or {}),
        )
    return PaymentSupportActionData(
        ticket=serialize_support_ticket(result.ticket),
        action=action_data,
        replayed=result.replayed,
    )


def support_idempotency_key(
    ticket_id: int,
    operation: str,
    request_id: str,
) -> str:
    return f"payment:support:{ticket_id}:{operation}:{request_id}:v1"


def _locked_ticket(db: Session, ticket_id: int) -> PaymentSupportTicket:
    ticket = db.scalar(
        select(PaymentSupportTicket)
        .where(PaymentSupportTicket.id == ticket_id)
        .with_for_update()
    )
    if ticket is None:
        raise PaymentSupportTicketNotFoundError()
    return ticket


def _active_support_action(
    db: Session,
    *,
    ticket_id: int,
) -> TelegramAction | None:
    prefix = f"payment:support:{ticket_id}:%"
    return db.scalar(
        select(TelegramAction)
        .where(
            TelegramAction.idempotency_key.like(prefix),
            TelegramAction.action_type.in_(SUPPORT_ACTION_TYPES),
            TelegramAction.status.in_(("planned", "processing")),
        )
        .order_by(TelegramAction.id.asc())
        .limit(1)
    )


def _latest_close_action(
    db: Session,
    *,
    ticket_id: int,
) -> TelegramAction | None:
    return db.scalar(
        select(TelegramAction)
        .where(
            TelegramAction.idempotency_key.like(
                f"payment:support:{ticket_id}:close:%"
            ),
            TelegramAction.action_type == "payment_support_close",
        )
        .order_by(TelegramAction.id.desc())
        .limit(1)
    )


def _audit(
    db: Session,
    *,
    owner: AdminUser,
    ticket: PaymentSupportTicket,
    action: str,
    description: str,
    details: dict,
) -> None:
    db.add(
        AuditLog(
            admin_user_id=owner.id,
            action=action,
            resource_type="payment_support_ticket",
            resource_id=str(ticket.id),
            description=description,
            details=details,
        )
    )


def _reopen_audit_for_request(
    db: Session,
    *,
    ticket_id: int,
    request_id: str,
) -> AuditLog | None:
    rows = db.scalars(
        select(AuditLog).where(
            AuditLog.action == "payment.support.reopen",
            AuditLog.resource_type == "payment_support_ticket",
            AuditLog.resource_id == str(ticket_id),
        )
    ).all()
    return next(
        (
            row
            for row in rows
            if (row.details or {}).get("request_id") == request_id
        ),
        None,
    )


def queue_support_reply(
    db: Session,
    *,
    owner: AdminUser,
    ticket_id: int,
    payload: PaymentSupportReplyRequest,
) -> SupportActionResult:
    try:
        ticket = _locked_ticket(db, ticket_id)
        key = support_idempotency_key(ticket_id, "reply", payload.request_id)
        existing = db.scalar(
            select(TelegramAction).where(TelegramAction.idempotency_key == key)
        )
        if existing is not None:
            existing_payload = dict(existing.payload or {})
            if existing_payload.get("reply_text") != payload.message:
                raise PaymentSupportConflictError(
                    "request_id sudah digunakan dengan isi balasan berbeda."
                )
            return SupportActionResult(ticket, existing, True)
        if ticket.status == "closed":
            raise PaymentSupportConflictError(
                "Ticket closed harus dibuka kembali sebelum dibalas."
            )
        active = _active_support_action(db, ticket_id=ticket_id)
        if active is not None:
            raise PaymentSupportConflictError(
                "Ticket masih memiliki support action aktif."
            )
        action = enqueue_telegram_action(
            db,
            action_type="payment_support_reply",
            bot_key="payment",
            user_id=ticket.user_id,
            chat_id=ticket.user_id,
            idempotency_key=key,
            created_by=owner.id,
            payload={
                "contract_version": 1,
                "support_ticket_id": ticket.id,
                "operation": "reply",
                "request_id": payload.request_id,
                "reply_text": payload.message,
                "target_user_id": ticket.user_id,
                "environment": settings.app_env,
                "worker_ready": True,
                "execution_enabled": settings.telegram_support_execution_enabled,
            },
        )
        _audit(
            db,
            owner=owner,
            ticket=ticket,
            action="payment.support.reply.queue",
            description=f"Balasan support ticket #{ticket.id} diantrikan.",
            details={
                "request_id": payload.request_id,
                "telegram_action_id": action.id,
                "target_user_id": ticket.user_id,
                "previous_status": ticket.status,
            },
        )
        db.commit()
        db.refresh(ticket)
        db.refresh(action)
        return SupportActionResult(ticket, action, False)
    except (PaymentSupportTicketNotFoundError, PaymentSupportConflictError):
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise


def close_support_ticket(
    db: Session,
    *,
    owner: AdminUser,
    ticket_id: int,
    payload: PaymentSupportActionRequest,
) -> SupportActionResult:
    try:
        ticket = _locked_ticket(db, ticket_id)
        key = support_idempotency_key(ticket_id, "close", payload.request_id)
        existing = db.scalar(
            select(TelegramAction).where(TelegramAction.idempotency_key == key)
        )
        if existing is not None:
            return SupportActionResult(ticket, existing, True)
        if ticket.status == "closed":
            return SupportActionResult(
                ticket,
                _latest_close_action(db, ticket_id=ticket_id),
                True,
            )
        active = _active_support_action(db, ticket_id=ticket_id)
        if active is not None:
            raise PaymentSupportConflictError(
                "Ticket masih memiliki support action aktif."
            )
        previous_status = ticket.status
        now = datetime.now(timezone.utc)
        ticket.status = "closed"
        ticket.replied_at = ticket.replied_at or now
        ticket.updated_at = now
        action = enqueue_telegram_action(
            db,
            action_type="payment_support_close",
            bot_key="payment",
            user_id=ticket.user_id,
            chat_id=ticket.user_id,
            idempotency_key=key,
            created_by=owner.id,
            payload={
                "contract_version": 1,
                "support_ticket_id": ticket.id,
                "operation": "close",
                "request_id": payload.request_id,
                "target_user_id": ticket.user_id,
                "environment": settings.app_env,
                "worker_ready": True,
                "execution_enabled": settings.telegram_support_execution_enabled,
            },
        )
        _audit(
            db,
            owner=owner,
            ticket=ticket,
            action="payment.support.close",
            description=f"Support ticket #{ticket.id} ditutup.",
            details={
                "request_id": payload.request_id,
                "telegram_action_id": action.id,
                "target_user_id": ticket.user_id,
                "previous_status": previous_status,
                "new_status": "closed",
            },
        )
        db.commit()
        db.refresh(ticket)
        db.refresh(action)
        return SupportActionResult(ticket, action, False)
    except (PaymentSupportTicketNotFoundError, PaymentSupportConflictError):
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise


def reopen_support_ticket(
    db: Session,
    *,
    owner: AdminUser,
    ticket_id: int,
    payload: PaymentSupportActionRequest,
) -> SupportActionResult:
    try:
        ticket = _locked_ticket(db, ticket_id)
        if _reopen_audit_for_request(
            db, ticket_id=ticket_id, request_id=payload.request_id
        ) is not None:
            return SupportActionResult(ticket, None, True)
        if ticket.status != "closed":
            raise PaymentSupportConflictError(
                "Hanya ticket closed yang dapat dibuka kembali."
            )
        active = _active_support_action(db, ticket_id=ticket_id)
        if active is not None:
            raise PaymentSupportConflictError(
                "Ticket masih memiliki support action aktif."
            )
        ticket.status = "open"
        ticket.updated_at = datetime.now(timezone.utc)
        _audit(
            db,
            owner=owner,
            ticket=ticket,
            action="payment.support.reopen",
            description=f"Support ticket #{ticket.id} dibuka kembali.",
            details={
                "request_id": payload.request_id,
                "previous_status": "closed",
                "new_status": "open",
            },
        )
        db.commit()
        db.refresh(ticket)
        return SupportActionResult(ticket, None, False)
    except (PaymentSupportTicketNotFoundError, PaymentSupportConflictError):
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise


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
