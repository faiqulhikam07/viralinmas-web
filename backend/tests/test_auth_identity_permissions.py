"""WEB-AUTH-06 permission-aware authenticated identity coverage."""

import os

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth.session import get_current_admin
from app.db.session import get_db
from app.main import app
from app.models import (
    BASELINE_ADMIN_PERMISSIONS,
    AdminPermission,
    AdminPermissionName,
    AdminRole,
    AdminUser,
)


def _env(role: AdminRole):
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    AdminUser.metadata.create_all(
        engine,
        tables=[AdminUser.__table__, AdminPermission.__table__],
    )
    db = Session(engine, expire_on_commit=False)
    user = AdminUser(
        id=14001 if role == AdminRole.OWNER else 14002,
        username="identity-owner" if role == AdminRole.OWNER else "identity-admin",
        password_hash="fake",
        role=role,
        is_active=True,
    )
    db.add(user)
    db.commit()

    previous = app.dependency_overrides.copy()

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_admin] = lambda: user
    client = TestClient(app, raise_server_exceptions=True)

    def cleanup():
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)
        db.close()
        engine.dispose()

    return client, db, user, cleanup


def test_owner_identity_exposes_complete_effective_permissions_without_rows():
    client, db, _, cleanup = _env(AdminRole.OWNER)
    try:
        response = client.get("/api/v1/auth/me")
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["role"] == "OWNER"
        assert data["permissions"] == sorted(BASELINE_ADMIN_PERMISSIONS)
        assert db.query(AdminPermission).count() == 0
    finally:
        cleanup()


def test_admin_identity_uses_current_db_grants_and_revoke_is_immediate():
    client, db, admin, cleanup = _env(AdminRole.ADMIN)
    try:
        empty = client.get("/api/v1/auth/me")
        assert empty.status_code == 200
        assert empty.json()["data"]["permissions"] == []

        db.add_all(
            [
                AdminPermission(
                    admin_user_id=admin.id,
                    permission=AdminPermissionName.CUSTOMERS_READ.value,
                ),
                AdminPermission(
                    admin_user_id=admin.id,
                    permission=AdminPermissionName.AUDIT_READ.value,
                ),
            ]
        )
        db.commit()

        granted = client.get("/api/v1/auth/me")
        assert granted.status_code == 200
        assert granted.json()["data"]["permissions"] == [
            AdminPermissionName.AUDIT_READ.value,
            AdminPermissionName.CUSTOMERS_READ.value,
        ]

        db.query(AdminPermission).filter(
            AdminPermission.admin_user_id == admin.id,
            AdminPermission.permission == AdminPermissionName.AUDIT_READ.value,
        ).delete()
        db.commit()

        revoked = client.get("/api/v1/auth/me")
        assert revoked.status_code == 200
        assert revoked.json()["data"]["permissions"] == [
            AdminPermissionName.CUSTOMERS_READ.value
        ]
    finally:
        cleanup()
