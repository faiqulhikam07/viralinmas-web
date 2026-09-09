from zoneinfo import ZoneInfo

import pytest

from app.models import (
    PaymentChannelPurpose,
    PaymentChannelStatus,
    TelegramChannelAccessType,
)
from scripts.import_payment_noncore_batch3 import (
    map_connected_channel,
    map_testimonial_channel,
    parse_access_type,
    parse_channel_status,
)


TZ = ZoneInfo("Asia/Jakarta")


def test_access_type_public():
    assert (
        parse_access_type("public")
        == TelegramChannelAccessType.PUBLIC
    )


def test_access_type_private():
    assert (
        parse_access_type("private")
        == TelegramChannelAccessType.PRIVATE
    )


def test_access_type_invalid():
    with pytest.raises(ValueError):
        parse_access_type("other")


def test_channel_status_active():
    assert (
        parse_channel_status("active")
        == PaymentChannelStatus.ACTIVE
    )


def test_channel_status_unknown():
    assert (
        parse_channel_status(None)
        == PaymentChannelStatus.UNKNOWN
    )


def test_channel_status_invalid():
    with pytest.raises(ValueError):
        parse_channel_status("broken")


def test_testimonial_mapping():
    row = {
        "name": "Test",
        "chat_id": None,
        "username": "channel",
        "type": "public",
        "link": "https://example.test",
        "created_at": "2026-09-01 10:00:00",
        "updated_at": "2026-09-01 10:00:00",
    }

    result = map_testimonial_channel(
        row,
        TZ,
    )

    assert (
        result["purpose"]
        == PaymentChannelPurpose.TESTIMONIAL
    )
    assert (
        result["status"]
        == PaymentChannelStatus.UNKNOWN
    )
    assert result["last_checked_at"] is None


def test_connected_mapping():
    row = {
        "name": "Connected",
        "chat_id": -100123,
        "username": None,
        "type": "private",
        "link": "https://example.test",
        "status": "active",
        "last_checked": "2026-09-01 10:00:00",
        "created_at": "2026-09-01 10:00:00",
        "updated_at": "2026-09-01 10:00:00",
    }

    result = map_connected_channel(
        row,
        TZ,
    )

    assert (
        result["purpose"]
        == PaymentChannelPurpose.CONNECTED
    )
    assert (
        result["access_type"]
        == TelegramChannelAccessType.PRIVATE
    )
    assert (
        result["status"]
        == PaymentChannelStatus.ACTIVE
    )
    assert result["last_checked_at"] is not None
