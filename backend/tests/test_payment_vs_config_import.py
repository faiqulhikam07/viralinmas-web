import pytest

from scripts.import_payment_noncore_batch6 import (
    parse_prices,
)


def test_prices_list():
    result = parse_prices(
        '[{"nama":"A","harga":1000}]'
    )

    assert isinstance(result, list)
    assert len(result) == 1


def test_empty_prices():
    assert parse_prices("[]") == []


def test_invalid_json():
    with pytest.raises(ValueError):
        parse_prices("invalid")


def test_prices_must_be_list():
    with pytest.raises(ValueError):
        parse_prices('{"nama":"A"}')
