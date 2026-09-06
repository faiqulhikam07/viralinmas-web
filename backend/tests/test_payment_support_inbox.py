from datetime import (
    datetime,
    timezone,
)

from sqlalchemy.dialects import (
    postgresql,
)

from app.models import (
    PaymentSupportTicket,
)
from app.services.payment_support_service import (
    build_support_ticket_query,
    normalize_support_search,
    serialize_support_ticket,
)


def make_ticket():
    now = datetime.now(
        timezone.utc
    )

    return PaymentSupportTicket(
        id=7,
        user_id=123456789,
        first_name="User Test",
        username="user_test",
        topic="Pembayaran",
        message="Pesan support private.",
        status="open",
        created_at=now,
        replied_at=None,
        legacy_owner_message_refs=[
            {
                "chat_id": 111,
                "message_id": 222,
            },
            {
                "chat_id": 111,
                "message_id": 333,
            },
        ],
        updated_at=now,
    )


def compile_query(query):
    return str(
        query.compile(
            dialect=(
                postgresql.dialect()
            ),
            compile_kwargs={
                "literal_binds": True,
            },
        )
    )


def test_support_search_trims_blank():
    assert (
        normalize_support_search(
            "   "
        )
        is None
    )

    assert (
        normalize_support_search(
            "  vip  "
        )
        == "vip"
    )


def test_support_status_filter_compiles():
    sql = compile_query(
        build_support_ticket_query(
            status_filter="open",
        )
    )

    assert (
        "payment_support_tickets"
        in sql
    )

    assert (
        "status = 'open'"
        in sql
    )


def test_support_search_compiles_user_and_topic():
    sql = compile_query(
        build_support_ticket_query(
            search="payment",
        )
    ).lower()

    assert "user_id" in sql
    assert "first_name" in sql
    assert "username" in sql
    assert "topic" in sql
    assert "message" in sql


def test_support_query_orders_newest_first():
    sql = compile_query(
        build_support_ticket_query()
    ).lower()

    assert (
        "created_at desc"
        in sql
    )

    assert "id desc" in sql


def test_support_serializer_redacts_legacy_refs():
    data = serialize_support_ticket(
        make_ticket()
    )

    dumped = data.model_dump()

    assert (
        dumped[
            "legacy_owner_message_count"
        ]
        == 2
    )

    assert (
        "legacy_owner_message_refs"
        not in dumped
    )

    assert (
        "chat_id"
        not in str(dumped)
    )

    assert (
        "message_id"
        not in str(dumped)
    )
