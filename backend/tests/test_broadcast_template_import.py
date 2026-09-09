import pytest

from app.models import BroadcastMediaType
from scripts.import_payment_noncore_batch4 import (
    map_template,
    normalize_media_type,
)


def test_null_media_becomes_text():
    assert (
        normalize_media_type(None)
        == BroadcastMediaType.TEXT
    )


def test_photo_media():
    assert (
        normalize_media_type("photo")
        == BroadcastMediaType.PHOTO
    )


def test_video_media():
    assert (
        normalize_media_type("video")
        == BroadcastMediaType.VIDEO
    )


def test_invalid_media():
    with pytest.raises(ValueError):
        normalize_media_type("audio")


def test_map_text_template():
    row = {
        "id": 7,
        "name": "Promo",
        "media_type": None,
        "file_id": None,
        "caption": "Hello",
        "button_text": "Open",
        "button_url": "https://example.test",
        "created_by": 123456,
    }

    result = map_template(row)

    assert result["id"] == 7
    assert (
        result["media_type"]
        == BroadcastMediaType.TEXT
    )
    assert result["legacy_created_by"] == 123456
    assert result["button_text"] == "Open"


def test_partial_button_rejected():
    row = {
        "id": 1,
        "name": "Broken",
        "media_type": None,
        "file_id": None,
        "caption": "Text",
        "button_text": "Open",
        "button_url": None,
        "created_by": None,
    }

    with pytest.raises(ValueError):
        map_template(row)


def test_photo_requires_file():
    row = {
        "id": 1,
        "name": "Photo",
        "media_type": "photo",
        "file_id": None,
        "caption": "Text",
        "button_text": None,
        "button_url": None,
        "created_by": None,
    }

    with pytest.raises(ValueError):
        map_template(row)
