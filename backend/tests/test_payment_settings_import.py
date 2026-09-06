import pytest

from scripts.import_payment_noncore_batch2 import (
    parse_legacy_bool,
)


@pytest.mark.parametrize(
    "value",
    [
        "1",
        "true",
        "TRUE",
        "yes",
        "on",
    ],
)
def test_parse_true(value):
    assert parse_legacy_bool(value) is True


@pytest.mark.parametrize(
    "value",
    [
        "0",
        "false",
        "FALSE",
        "no",
        "off",
    ],
)
def test_parse_false(value):
    assert parse_legacy_bool(value) is False


def test_parse_invalid():
    with pytest.raises(ValueError):
        parse_legacy_bool("invalid")
