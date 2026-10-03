from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.models import AdminRole, AdminUser, AuditLog, PaymentBotAdmin
from app.schemas.payment_talent import (
    PaymentTalentCreatePayload,
    PaymentTalentUpdatePayload,
)
from app.services.payment_talent_service import (
    PaymentTalentNotFoundError, get_payment_talent, update_payment_talent,
)


def owner():
    return AdminUser(id=1, username="owner", password_hash="x", role=AdminRole.OWNER, is_active=True)


def talent():
    now = datetime.now(timezone.utc)
    return PaymentBotAdmin(id=123456, nama="Talent A", vs_enabled=True, created_at=now, updated_at=now)


class FakeDb:
    def __init__(self, row): self.row=row; self.added=[]; self.commits=0; self.refreshes=0
    def get(self, model, key): assert model is PaymentBotAdmin; return self.row if key == getattr(self.row, "id", None) else None
    def add(self, row): self.added.append(row)
    def commit(self): self.commits += 1
    def refresh(self, row): self.refreshes += 1
    def rollback(self): pass


def test_talent_name_normalized():
    payload = PaymentTalentCreatePayload(id=10, nama="  Nama  ", vs_enabled=True)
    assert payload.nama == "Nama"


def test_talent_id_must_be_positive():
    with pytest.raises(ValidationError):
        PaymentTalentCreatePayload(id=0, nama="Nama", vs_enabled=True)


def test_get_missing_talent():
    class MissingDb:
        def get(self, model, key): return None
    with pytest.raises(PaymentTalentNotFoundError): get_payment_talent(MissingDb(), 99)


def test_update_talent_audited():
    row=talent(); db=FakeDb(row)
    updated, changed = update_payment_talent(
        db=db, owner=owner(), talent=row,
        payload=PaymentTalentUpdatePayload(nama="Talent Baru", vs_enabled=False),
    )
    assert updated.nama == "Talent Baru"
    assert updated.vs_enabled is False
    assert set(changed) == {"nama", "vs_enabled"}
    assert any(isinstance(item, AuditLog) for item in db.added)
    assert db.commits == 1
    assert db.refreshes == 1
