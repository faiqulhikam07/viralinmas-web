"""WEB-AUTH-03 granular ADMIN permission baseline coverage."""

from sqlalchemy import BigInteger, Integer, JSON, MetaData, create_engine, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient
import pytest

from app.auth.password import hash_password
from app.auth.session import get_current_admin
from app.db.session import get_db
from app.main import app
from app.models import (
    BASELINE_ADMIN_PERMISSIONS,
    AdminLoginAttempt,
    AdminPermission,
    AdminPermissionName,
    AdminRole,
    AdminUser,
    AuditLog,
)


OWNER_PASSWORD = "OwnerPass12345!"
NEW_ADMIN_PASSWORD = "NewAdminPass12345!"


def _create_env():
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    metadata = MetaData()
    for model in (
        AdminUser,
        AdminPermission,
        AdminLoginAttempt,
        AuditLog,
    ):
        model.__table__.to_metadata(metadata)
    for table in metadata.tables.values():
        for column in table.columns:
            if isinstance(column.type, JSONB):
                column.type = JSON()
            if column.primary_key and isinstance(column.type, BigInteger):
                column.type = Integer()
    metadata.create_all(engine)

    db = Session(engine, expire_on_commit=False)
    owner = AdminUser(
        id=980,
        username="permission-owner",
        password_hash=hash_password(OWNER_PASSWORD),
        role=AdminRole.OWNER,
        is_active=True,
    )
    admin = AdminUser(
        id=981,
        username="permission-admin",
        password_hash=hash_password("PermissionAdmin12345!"),
        role=AdminRole.ADMIN,
        is_active=True,
    )
    db.add_all([owner, admin])
    db.commit()

    previous = app.dependency_overrides.copy()
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_admin] = lambda: owner
    client = TestClient(app, raise_server_exceptions=True)

    def cleanup():
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)
        db.close()
        engine.dispose()

    return client, db, owner, admin, cleanup


@pytest.fixture()
def permission_env():
    env = _create_env()
    yield env
    env[-1]()


def _permissions(db: Session, admin_id: int) -> list[str]:
    return list(
        db.scalars(
            select(AdminPermission.permission)
            .where(AdminPermission.admin_user_id == admin_id)
            .order_by(AdminPermission.permission)
        ).all()
    )


def test_owner_can_replace_admin_permissions_with_fresh_reauth(permission_env):
    client, db, _, admin, _ = permission_env

    response = client.patch(
        f"/api/v1/admins/{admin.id}/permissions",
        json={
            "permissions": ["audit.read"],
            "owner_password": OWNER_PASSWORD,
        },
    )

    assert response.status_code == 200, response.text
    assert response.json()["data"]["permissions"] == ["audit.read"]
    assert _permissions(db, admin.id) == ["audit.read"]
    audit = db.scalar(
        select(AuditLog)
        .where(AuditLog.action == "admin.permissions.update")
        .order_by(AuditLog.id.desc())
    )
    assert audit is not None
    assert audit.resource_id == str(admin.id)
    assert OWNER_PASSWORD not in (audit.description or "")


def test_permission_update_reauths_before_target_lookup(permission_env):
    client, _, _, _, _ = permission_env

    wrong = client.patch(
        "/api/v1/admins/999999/permissions",
        json={
            "permissions": [],
            "owner_password": "wrong",
        },
    )
    assert wrong.status_code == 403

    proved = client.patch(
        "/api/v1/admins/999999/permissions",
        json={
            "permissions": [],
            "owner_password": OWNER_PASSWORD,
        },
    )
    assert proved.status_code == 404


def test_admin_requires_exact_audit_permission_and_owner_bypasses(permission_env):
    client, db, owner, admin, _ = permission_env

    # OWNER remains superuser without stored permission rows.
    owner_response = client.get("/api/v1/audit-logs")
    assert owner_response.status_code == 200

    app.dependency_overrides[get_current_admin] = lambda: admin
    denied = client.get("/api/v1/audit-logs")
    assert denied.status_code == 403

    db.add(
        AdminPermission(
            admin_user_id=admin.id,
            permission=AdminPermissionName.BOTS_READ.value,
        )
    )
    db.commit()
    wrong_grant = client.get("/api/v1/audit-logs")
    assert wrong_grant.status_code == 403

    db.add(
        AdminPermission(
            admin_user_id=admin.id,
            permission=AdminPermissionName.AUDIT_READ.value,
        )
    )
    db.commit()
    allowed = client.get("/api/v1/audit-logs")
    assert allowed.status_code == 200


def test_new_admin_receives_backward_compatible_pilot_grants(permission_env):
    client, db, _, _, _ = permission_env

    created = client.post(
        "/api/v1/admins",
        json={
            "username": "permission-created",
            "password": NEW_ADMIN_PASSWORD,
            "owner_password": OWNER_PASSWORD,
        },
    )

    assert created.status_code == 201, created.text
    data = created.json()["data"]
    assert data["permissions"] == sorted(BASELINE_ADMIN_PERMISSIONS)
    assert _permissions(db, data["id"]) == sorted(BASELINE_ADMIN_PERMISSIONS)
