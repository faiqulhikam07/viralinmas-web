from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from fastapi.routing import APIRoute
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.db.session import get_db
from app.main import app
from app.api.v1.payment_promos import router
from app.auth.rbac import require_owner
from app.models import (
    AdminRole,
    AdminUser,
    AuditLog,
    Promo,
)
from app.schemas.payment_promos import (
    PaymentPromoCreate,
    PaymentPromoUpdate,
)
from app.services.payment_promo_management_service import (
    PaymentPromoConflictError,
    PaymentPromoNotFoundError,
    create_payment_promo,
    get_payment_promo,
    list_payment_promos,
    set_payment_promo_active,
    update_payment_promo,
)


def owner() -> AdminUser:
    return AdminUser(
        id=1,
        username="owner-test",
        password_hash="test",
        role=AdminRole.OWNER,
        is_active=True,
    )


def promo() -> Promo:
    return Promo(
        kode="HEMAT",
        kuota=10,
        terpakai=2,
        harga=5000,
        persen=None,
        type="fixed",
    )


class FakeDb:
    def __init__(
        self,
        row=None,
        *,
        flush_error=None,
    ):
        self.row = row
        self.flush_error = flush_error
        self.added = []
        self.commits = 0
        self.rollbacks = 0
        self.refreshes = 0

    def get(self, model, key):
        assert model is Promo
        if self.row is None:
            return None
        return (
            self.row
            if key == self.row.kode
            else None
        )

    def add(self, row):
        self.added.append(row)

    def flush(self):
        if self.flush_error is not None:
            raise self.flush_error

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1

    def refresh(self, row):
        self.refreshes += 1


@pytest.mark.parametrize(
    "code",
    [
        "B04SMOKE",
        "PROMO10",
        "VIP-20",
        "NEW_USER",
    ],
)
def test_create_schema_accepts_allowed_code_formats(code):
    payload = PaymentPromoCreate(
        kode=code,
        kuota=10,
        harga=5000,
        persen=None,
        type="fixed",
    )
    assert payload.kode == code.upper()


@pytest.mark.parametrize(
    "code",
    [
        "PROMO 10",
        "ABC/DEF",
        "C:\\DEV",
        "PROMO@10",
        "PROMO.TEST",
    ],
)
def test_create_schema_rejects_invalid_code_formats(code):
    with pytest.raises(ValidationError):
        PaymentPromoCreate(
            kode=code,
            kuota=10,
            harga=5000,
            persen=None,
            type="fixed",
        )


@pytest.mark.parametrize(
    "values",
    [
        {
            "kode": "FIXED",
            "kuota": 10,
            "harga": None,
            "persen": None,
            "type": "fixed",
        },
        {
            "kode": "PERCENT",
            "kuota": 10,
            "harga": 1000,
            "persen": 10,
            "type": "percent",
        },
    ],
)
def test_schema_rejects_inconsistent_discount(values):
    with pytest.raises(ValidationError):
        PaymentPromoCreate(**values)


@pytest.mark.parametrize(
    "kuota",
    [
        None,
        0,
        -1,
    ],
)
def test_create_schema_rejects_non_positive_quota(kuota):
    with pytest.raises(ValidationError):
        PaymentPromoCreate(
            kode="HEMAT",
            kuota=kuota,
            harga=5000,
            persen=None,
            type="fixed",
        )


def test_create_schema_rejects_missing_quota():
    with pytest.raises(ValidationError):
        PaymentPromoCreate(
            kode="HEMAT",
            harga=5000,
            persen=None,
            type="fixed",
        )


@pytest.mark.parametrize(
    "kuota",
    [
        None,
        0,
        -1,
    ],
)
def test_update_schema_rejects_non_positive_quota(kuota):
    with pytest.raises(ValidationError):
        PaymentPromoUpdate(
            kuota=kuota,
            harga=5000,
            persen=None,
            type="fixed",
        )


def test_create_promo_persists_positive_quota():
    payload = PaymentPromoCreate(
        kode="HEMAT",
        kuota=25,
        harga=5000,
        persen=None,
        type="fixed",
    )

    row = create_payment_promo(
        db=FakeDb(),
        owner=owner(),
        payload=payload,
    )

    assert row.kuota == 25


def test_update_promo_persists_positive_quota():
    row = promo()
    db = FakeDb(row)
    payload = PaymentPromoUpdate(
        kuota=7,
        harga=5000,
        persen=None,
        type="fixed",
    )

    updated, changed_fields = update_payment_promo(
        db=db,
        owner=owner(),
        promo=row,
        payload=payload,
    )

    assert updated.kuota == 7
    assert changed_fields == ["kuota"]


def test_create_promo_starts_unused_and_audited():
    db = FakeDb()
    payload = PaymentPromoCreate(
        kode="HEMAT",
        kuota=10,
        harga=5000,
        persen=None,
        type="fixed",
    )

    row = create_payment_promo(
        db=db,
        owner=owner(),
        payload=payload,
    )

    assert row.terpakai == 0
    audits = [
        item
        for item in db.added
        if isinstance(item, AuditLog)
    ]
    assert len(audits) == 1
    assert audits[0].action == "payment.promo.create"
    assert audits[0].details == {
        "type": "fixed",
        "kuota": 10,
        "harga": 5000,
        "persen": None,
    }
    assert db.commits == 1
    assert db.refreshes == 1


def test_create_duplicate_promo_rolls_back():
    db = FakeDb(
        flush_error=IntegrityError(
            "duplicate",
            {},
            Exception("duplicate"),
        )
    )
    payload = PaymentPromoCreate(
        kode="HEMAT",
        kuota=10,
        harga=5000,
        persen=None,
        type="fixed",
    )

    with pytest.raises(PaymentPromoConflictError):
        create_payment_promo(
            db=db,
            owner=owner(),
            payload=payload,
        )

    assert db.rollbacks == 1


def test_get_promo_normalizes_path_code():
    row = promo()
    assert get_payment_promo(
        FakeDb(row),
        " hemat ",
    ) is row


def test_get_missing_promo():
    with pytest.raises(PaymentPromoNotFoundError):
        get_payment_promo(FakeDb(), "missing")


def test_list_promos_returns_scalar_rows():
    rows = [
        promo(),
        Promo(
            kode="PROMO10",
            kuota=None,
            terpakai=0,
            harga=None,
            persen=10,
            type="percent",
        ),
    ]
    db = MagicMock()
    db.scalars.return_value.all.return_value = rows

    assert list_payment_promos(db) == rows
    db.scalars.assert_called_once()


def test_update_promo_is_audited():
    row = promo()
    db = FakeDb(row)
    payload = PaymentPromoUpdate(
        kuota=20,
        harga=None,
        persen=15,
        type="percent",
    )

    updated, changed_fields = update_payment_promo(
        db=db,
        owner=owner(),
        promo=row,
        payload=payload,
    )

    assert updated.kuota == 20
    assert updated.harga is None
    assert updated.persen == 15
    assert updated.type == "percent"
    assert set(changed_fields) == {
        "kuota",
        "harga",
        "persen",
        "type",
    }
    audit = next(
        item
        for item in db.added
        if isinstance(item, AuditLog)
    )
    assert audit.action == "payment.promo.update"
    assert audit.details == {
        "changed_fields": [
            "kuota",
            "harga",
            "persen",
            "type",
        ],
        "values": {
            "kuota": 20,
            "harga": None,
            "persen": 15,
            "type": "percent",
        },
    }
    assert db.commits == 1
    assert db.refreshes == 1


def test_noop_update_does_not_write_audit():
    row = promo()
    db = FakeDb(row)
    payload = PaymentPromoUpdate(
        kuota=row.kuota,
        harga=row.harga,
        persen=row.persen,
        type="fixed",
    )

    _, changed_fields = update_payment_promo(
        db=db,
        owner=owner(),
        promo=row,
        payload=payload,
    )

    assert changed_fields == []
    assert db.added == []
    assert db.commits == 0


def test_promo_lifecycle_is_audited_and_noop_is_safe():
    row = promo()
    row.is_active = True
    db = FakeDb(row)

    updated, changed = set_payment_promo_active(
        db=db,
        owner=owner(),
        promo=row,
        is_active=False,
    )

    assert updated.is_active is False
    assert changed is True
    audit = next(
        item
        for item in db.added
        if isinstance(item, AuditLog)
    )
    assert audit.action == "payment.promo.deactivate"
    assert audit.details == {"is_active": False}
    assert db.commits == 1

    db = FakeDb(row)
    _, changed = set_payment_promo_active(
        db=db,
        owner=owner(),
        promo=row,
        is_active=False,
    )
    assert changed is False
    assert db.added == []
    assert db.commits == 0


def test_all_promo_routes_require_owner():
    routes = [
        route
        for route in router.routes
        if isinstance(route, APIRoute)
    ]
    assert {
        (
            route.path,
            frozenset(route.methods),
        )
        for route in routes
    } == {
        ("/payment/promos", frozenset({"GET"})),
        ("/payment/promos", frozenset({"POST"})),
        (
            "/payment/promos/{promo_code}",
            frozenset({"GET"}),
        ),
        (
            "/payment/promos/{promo_code}",
            frozenset({"PUT"}),
        ),
        (
            "/payment/promos/{promo_code}/lifecycle",
            frozenset({"PATCH"}),
        ),
    }
    for route in routes:
        assert require_owner in {
            dependency.call
            for dependency in route.dependant.dependencies
        }


def _promo_api_client(db):
    previous_overrides = app.dependency_overrides.copy()
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[require_owner] = lambda: owner()

    def restore():
        app.dependency_overrides = previous_overrides

    return TestClient(app), restore


@pytest.mark.parametrize(
    "body",
    [
        {
            "kode": "NULLQUOTA",
            "kuota": None,
            "harga": 5000,
            "persen": None,
            "type": "fixed",
        },
        {
            "kode": "ZEROQUOTA",
            "kuota": 0,
            "harga": 5000,
            "persen": None,
            "type": "fixed",
        },
        {
            "kode": "NOQUOTA",
            "harga": 5000,
            "persen": None,
            "type": "fixed",
        },
    ],
)
def test_create_promo_route_rejects_missing_or_invalid_quota(body):
    db = FakeDb()
    client, restore = _promo_api_client(db)
    try:
        response = client.post(
            "/api/v1/payment/promos",
            json=body,
        )
    finally:
        restore()

    assert response.status_code == 422
    assert db.added == []
    assert db.commits == 0


def test_create_promo_route_accepts_positive_quota():
    db = FakeDb()
    client, restore = _promo_api_client(db)
    try:
        response = client.post(
            "/api/v1/payment/promos",
            json={
                "kode": "hemat",
                "kuota": 25,
                "harga": 5000,
                "persen": None,
                "type": "fixed",
            },
        )
    finally:
        restore()

    assert response.status_code == 201
    assert response.json()["data"]["kuota"] == 25
    created = next(
        item
        for item in db.added
        if isinstance(item, Promo)
    )
    assert created.kuota == 25


@pytest.mark.parametrize(
    "kuota",
    [
        None,
        0,
    ],
)
def test_update_promo_route_rejects_non_positive_quota(kuota):
    row = promo()
    db = FakeDb(row)
    client, restore = _promo_api_client(db)
    try:
        response = client.put(
            "/api/v1/payment/promos/HEMAT",
            json={
                "kuota": kuota,
                "harga": 5000,
                "persen": None,
                "type": "fixed",
            },
        )
    finally:
        restore()

    assert response.status_code == 422
    assert row.kuota == 10
    assert db.added == []
    assert db.commits == 0


@pytest.mark.parametrize(
    ("path", "method"),
    [
        ("/api/v1/payment/promos/HEMAT", "PUT"),
        (
            "/api/v1/payment/promos/HEMAT/lifecycle",
            "PATCH",
        ),
    ],
)
def test_promo_mutation_cors_preflight(
    path,
    method,
):
    response = TestClient(app).options(
        path,
        headers={
            "Origin": settings.frontend_origin,
            "Access-Control-Request-Method": method,
            "Access-Control-Request-Headers": "content-type",
        },
    )

    assert response.status_code == 200
    assert response.headers[
        "access-control-allow-origin"
    ] == settings.frontend_origin
    assert response.headers[
        "access-control-allow-credentials"
    ] == "true"
    assert method in {
        item.strip()
        for item in response.headers[
            "access-control-allow-methods"
        ].split(",")
    }
