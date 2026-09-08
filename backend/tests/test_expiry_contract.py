import pytest
from pydantic import ValidationError

from app.schemas.payment_package_write import (
    VipPackageCreate,
    VipPackageUpdate,
)


def test_package_duration_accepts_lifetime():
    payload = VipPackageCreate(
        nama="VIP Lifetime",
        harga=100_000,
        duration_days=None,
    )

    assert payload.duration_days is None


def test_package_duration_accepts_bounded_days():
    payload = VipPackageUpdate(
        duration_days=30,
    )

    assert payload.duration_days == 30


@pytest.mark.parametrize(
    "duration_days",
    [0, -1, 3651],
)
def test_package_duration_rejects_invalid_days(
    duration_days,
):
    with pytest.raises(
        ValidationError
    ):
        VipPackageUpdate(
            duration_days=duration_days,
        )
