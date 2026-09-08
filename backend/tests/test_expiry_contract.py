from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.models.vip_entitlement import (
    VipEntitlement,
    active_entitlement_predicate,
    entitlement_is_active,
    entitlement_is_expired,
)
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


def test_lifetime_entitlement_is_active():
    entitlement = VipEntitlement(
        status="active",
        expires_at=None,
    )

    assert entitlement_is_active(entitlement)


def test_unexpired_entitlement_is_active():
    now = datetime.now(timezone.utc)

    entitlement = VipEntitlement(
        status="active",
        expires_at=now + timedelta(days=1),
    )

    assert entitlement_is_active(
        entitlement,
        reference_time=now,
    )


def test_expired_entitlement_is_not_active():
    now = datetime.now(timezone.utc)

    entitlement = VipEntitlement(
        status="active",
        expires_at=now - timedelta(seconds=1),
    )

    assert not entitlement_is_active(
        entitlement,
        reference_time=now,
    )
    assert entitlement_is_expired(
        entitlement,
        reference_time=now,
    )


def test_active_entitlement_query_excludes_expired():
    now = datetime.now(timezone.utc)
    engine = create_engine(
        "sqlite+pysqlite:///:memory:"
    )
    VipEntitlement.__table__.create(engine)

    with Session(engine) as session:
        session.add_all(
            [
                VipEntitlement(
                    id=1,
                    user_id=1,
                    package_id=1,
                    status="active",
                    expires_at=None,
                ),
                VipEntitlement(
                    id=2,
                    user_id=2,
                    package_id=1,
                    status="active",
                    expires_at=(
                        now + timedelta(days=1)
                    ),
                ),
                VipEntitlement(
                    id=3,
                    user_id=3,
                    package_id=1,
                    status="active",
                    expires_at=(
                        now - timedelta(seconds=1)
                    ),
                ),
            ]
        )
        session.commit()

        active_ids = set(
            session.scalars(
                select(VipEntitlement.id).where(
                    active_entitlement_predicate(
                        now
                    )
                )
            ).all()
        )

    assert active_ids == {1, 2}
