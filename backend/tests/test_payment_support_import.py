from zoneinfo import ZoneInfo

import pytest

from scripts.import_payment_noncore_batch5 import (
    map_ticket,
    parse_owner_refs,
)


TZ = ZoneInfo("Asia/Jakarta")


def sample_row(**changes):
    row = {
        "id": 1,
        "user_id": 123,
        "first_name": "User",
        "username": None,
        "topic": "Pembayaran",
        "message": "Test",
        "status": "open",
        "created_at": "2026-09-01 10:00:00",
        "replied_at": None,
        "owner_messages_json": "[]",
    }

    row.update(changes)
    return row


def test_owner_refs():
    result = parse_owner_refs(
        '[{"chat_id": 1, "message_id": 2}]'
    )

    assert len(result) == 1


def test_invalid_owner_refs():
    with pytest.raises(ValueError):
        parse_owner_refs('{"chat_id": 1}')


def test_open_ticket():
    result = map_ticket(
        sample_row(),
        TZ,
    )

    assert result["status"] == "open"
    assert result["replied_at"] is None


def test_replied_requires_time():
    with pytest.raises(ValueError):
        map_ticket(
            sample_row(status="replied"),
            TZ,
        )


def test_replied_ticket():
    result = map_ticket(
        sample_row(
            status="replied",
            replied_at="2026-09-01 11:00:00",
        ),
        TZ,
    )

    assert result["replied_at"] is not None

def test_signature_accepts_owner_ref_list():
    from scripts.import_payment_noncore_batch5 import signature

    row = {
        "id": 1,
        "user_id": 123,
        "first_name": "User",
        "username": None,
        "topic": "Pembayaran",
        "message": "Test",
        "status": "open",
        "created_at": None,
        "replied_at": None,
        "legacy_owner_message_refs": [
            {
                "chat_id": 1,
                "message_id": 2,
            }
        ],
    }

    assert isinstance(hash(signature(row)), int)
