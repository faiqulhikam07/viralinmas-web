import os

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")

from datetime import datetime
from sqlalchemy import JSON, MetaData, create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from sqlalchemy.dialects.postgresql import JSONB

from app.auth.password import hash_password
from app.auth.session import get_current_admin
from app.db.session import get_db
from app.main import app
from app.models import (
    AdminLoginAttempt,
    AdminRole,
    AdminUser,
    AuditLog,
    BotDefinition,
    BotDefinitionRelease,
    Product,
)
from app.schemas.bot_definition import (
    BotDefinitionCreate,
    BotDefinitionUpdate,
    BotReleaseCreate,
    BotReleaseUpdate,
)
from app.services.bot_definition_service import (
    BotDefinitionConflictError,
    BotDefinitionNotFoundError,
    create_definition,
    create_release,
    get_current_release,
    get_definition,
    get_release,
    list_definitions,
    list_releases,
    update_definition,
    update_release,
)


OWNER_PASSWORD = "SyntheticOwnerReauth12345!"
OWNER_PASSWORD_HASH = hash_password(OWNER_PASSWORD)


def make_session() -> Session:
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    metadata = MetaData()
    for model in (
        Product,
        BotDefinition,
        BotDefinitionRelease,
        AdminUser,
        AuditLog,
        AdminLoginAttempt,
    ):
        table = model.__table__.to_metadata(metadata)
        for column in table.columns:
            if isinstance(column.type, JSONB):
                column.type = JSON()
                # SQLite doesn't understand '{}'::jsonb
                if column.server_default is not None:
                    column.server_default = None
    metadata.create_all(engine)

    return Session(engine)


def seed_product(db: Session, slug: str = "payment-bot", name: str = "Payment Bot") -> Product:
    product = Product(slug=slug, name=name, description=None, is_active=True)
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


def make_owner(db: Session) -> AdminUser:
    owner = AdminUser(
        id=2001,
        username="owner",
        password_hash=OWNER_PASSWORD_HASH,
        role=AdminRole.OWNER,
        is_active=True,
    )
    db.add(owner)
    db.commit()
    return owner


def test_definition_creation_and_read() -> None:
    with make_session() as db:
        product = seed_product(db)
        owner = make_owner(db)

        definition = create_definition(
            db,
            owner=owner,
            payload=BotDefinitionCreate(key="payment-v1", product_id=product.id),
        )
        assert definition.key == "payment-v1"
        assert definition.product_id == product.id
        assert definition.is_active is True

        found = get_definition(db, definition.id)
        assert found.id == definition.id


def test_definition_duplicate_key_rejected() -> None:
    with make_session() as db:
        product = seed_product(db)
        owner = make_owner(db)

        create_definition(db, owner=owner, payload=BotDefinitionCreate(key="dup", product_id=product.id))
        try:
            create_definition(db, owner=owner, payload=BotDefinitionCreate(key="dup", product_id=product.id))
            assert False, "expected conflict"
        except BotDefinitionConflictError:
            pass


def test_definition_duplicate_product_rejected() -> None:
    with make_session() as db:
        product = seed_product(db)
        owner = make_owner(db)

        create_definition(db, owner=owner, payload=BotDefinitionCreate(key="a", product_id=product.id))
        try:
            create_definition(db, owner=owner, payload=BotDefinitionCreate(key="b", product_id=product.id))
            assert False, "expected conflict"
        except BotDefinitionConflictError:
            pass


def test_definition_invalid_product_fk_rejected() -> None:
    with make_session() as db:
        owner = make_owner(db)
        try:
            create_definition(db, owner=owner, payload=BotDefinitionCreate(key="x", product_id=999))
            assert False, "expected not found"
        except BotDefinitionNotFoundError:
            pass


def test_definition_update_lifecycle_audited() -> None:
    with make_session() as db:
        product = seed_product(db)
        owner = make_owner(db)

        definition = create_definition(
            db,
            owner=owner,
            payload=BotDefinitionCreate(key="lc", product_id=product.id),
        )
        definition, changed = update_definition(
            db,
            owner=owner,
            definition=definition,
            payload=BotDefinitionUpdate(is_active=False),
        )
        assert changed is True
        assert definition.is_active is False

        actions = [
            row.action
            for row in db.query(AuditLog)
            .filter(AuditLog.resource_type == "bot_definition")
            .order_by(AuditLog.id)
            .all()
        ]
        assert actions == [
            "rental.bot_definition.create",
            "rental.bot_definition.deactivate",
        ]


def test_release_creation_uniqueness_per_definition() -> None:
    with make_session() as db:
        product = seed_product(db)
        owner = make_owner(db)

        definition = create_definition(
            db,
            owner=owner,
            payload=BotDefinitionCreate(key="rel", product_id=product.id),
        )
        r1 = create_release(
            db,
            owner=owner,
            definition=definition,
            payload=BotReleaseCreate(version="1.0.0", is_current=True),
        )
        assert r1.version == "1.0.0"
        assert r1.is_current is True

        try:
            create_release(
                db,
                owner=owner,
                definition=definition,
                payload=BotReleaseCreate(version="1.0.0"),
            )
            assert False, "expected conflict"
        except BotDefinitionConflictError:
            pass

        r2 = create_release(
            db,
            owner=owner,
            definition=definition,
            payload=BotReleaseCreate(version="1.1.0"),
        )
        assert r2.version == "1.1.0"
        assert r2.is_current is False


def test_release_single_current_enforced() -> None:
    with make_session() as db:
        product = seed_product(db)
        owner = make_owner(db)

        definition = create_definition(
            db,
            owner=owner,
            payload=BotDefinitionCreate(key="curr", product_id=product.id),
        )
        r1 = create_release(
            db,
            owner=owner,
            definition=definition,
            payload=BotReleaseCreate(version="1.0.0", is_current=True),
        )
        assert get_current_release(db, definition_id=definition.id).id == r1.id

        r2 = create_release(
            db,
            owner=owner,
            definition=definition,
            payload=BotReleaseCreate(version="2.0.0", is_current=True),
        )
        assert get_current_release(db, definition_id=definition.id).id == r2.id
        assert r1.is_current is False


def test_release_runtime_metadata_validated_non_secret() -> None:
    from pydantic import ValidationError

    with make_session() as db:
        product = seed_product(db)
        owner = make_owner(db)

        definition = create_definition(
            db,
            owner=owner,
            payload=BotDefinitionCreate(key="meta", product_id=product.id),
        )

        ok = create_release(
            db,
            owner=owner,
            definition=definition,
            payload=BotReleaseCreate(
                version="1.0.0",
                runtime_metadata={"runtime": "python", "entrypoint": "main:app"},
            ),
        )
        assert ok.runtime_metadata == {"runtime": "python", "entrypoint": "main:app"}

        for bad in (
            {"bot_token": "x"},
            {"secret": "x"},
            {"password": "x"},
            {"artifact_url": "x"},
            {"image": "x"},
            {"server_path": "x"},
        ):
            try:
                BotReleaseCreate(version="x", runtime_metadata=bad)
                assert False, f"expected rejection for {bad}"
            except ValidationError:
                pass


def test_release_update_activates_current_logic() -> None:
    with make_session() as db:
        product = seed_product(db)
        owner = make_owner(db)

        definition = create_definition(
            db,
            owner=owner,
            payload=BotDefinitionCreate(key="act", product_id=product.id),
        )
        r1 = create_release(
            db,
            owner=owner,
            definition=definition,
            payload=BotReleaseCreate(version="1.0.0", is_current=True),
        )
        r2 = create_release(
            db,
            owner=owner,
            definition=definition,
            payload=BotReleaseCreate(version="2.0.0"),
        )

        updated, changed = update_release(
            db,
            owner=owner,
            release=r2,
            payload=BotReleaseUpdate(is_current=True),
        )
        assert changed is True
        assert updated.is_current is True
        assert get_current_release(db, definition_id=definition.id).id == r2.id

        updated, changed = update_release(
            db,
            owner=owner,
            release=r1,
            payload=BotReleaseUpdate(is_current=True),
        )
        assert get_current_release(db, definition_id=definition.id).id == r1.id


def test_release_inactive_cannot_be_current() -> None:
    with make_session() as db:
        product = seed_product(db)
        owner = make_owner(db)

        definition = create_definition(
            db,
            owner=owner,
            payload=BotDefinitionCreate(key="inact", product_id=product.id),
        )
        r1 = create_release(
            db,
            owner=owner,
            definition=definition,
            payload=BotReleaseCreate(version="1.0.0", is_current=True),
        )

        try:
            update_release(
                db,
                owner=owner,
                release=r1,
                payload=BotReleaseUpdate(is_active=False, is_current=True),
            )
            assert False, "expected conflict"
        except BotDefinitionConflictError:
            pass


def test_no_botinstance_or_provisioning_side_effects() -> None:
    from sqlalchemy import inspect

    with make_session() as db:
        product = seed_product(db)
        owner = make_owner(db)

        definition = create_definition(
            db,
            owner=owner,
            payload=BotDefinitionCreate(key="noinst", product_id=product.id),
        )
        create_release(
            db,
            owner=owner,
            definition=definition,
            payload=BotReleaseCreate(version="1.0.0"),
        )

        # Verify BotInstance-related tables don't exist in test DB
        inspector = inspect(db.bind)
        tables = inspector.get_table_names()
        assert "bot_instances" not in tables
        assert "bot_instance" not in tables
        assert "bot_instance_configs" not in tables


def test_no_secret_fields_in_models() -> None:
    with make_session() as db:
        product = seed_product(db)
        owner = make_owner(db)

        definition = create_definition(
            db,
            owner=owner,
            payload=BotDefinitionCreate(key="nosecret", product_id=product.id),
        )
        release = create_release(
            db,
            owner=owner,
            definition=definition,
            payload=BotReleaseCreate(version="1.0.0"),
        )

        for field in ("token", "secret", "password", "credential", "bot_token", "telegram_token"):
            assert not hasattr(definition, field)
            assert not hasattr(release, field)


def test_api_requires_owner_for_mutations() -> None:
    from fastapi.testclient import TestClient

    with make_session() as db:
        owner = make_owner(db)
        admin = AdminUser(
            id=2002, username="admin", password_hash="fake", role=AdminRole.ADMIN, is_active=True
        )
        db.add(admin)
        db.commit()

        product = seed_product(db)

        def override_get_db():
            yield db

        app.dependency_overrides[get_db] = override_get_db

        owner_client = TestClient(app, raise_server_exceptions=False)
        app.dependency_overrides[get_current_admin] = lambda: owner
        resp = owner_client.post(
            "/api/v1/bot-definitions",
            json={"key": "api1", "product_id": product.id, "owner_password": OWNER_PASSWORD},
        )
        assert resp.status_code == 201

        app.dependency_overrides[get_current_admin] = lambda: admin
        admin_client = TestClient(app, raise_server_exceptions=False)
        resp = admin_client.post(
            "/api/v1/bot-definitions",
            json={"key": "api2", "product_id": product.id, "owner_password": OWNER_PASSWORD},
        )
        assert resp.status_code == 403

        app.dependency_overrides.clear()


def test_api_read_only_admin_access() -> None:
    from fastapi.testclient import TestClient

    with make_session() as db:
        owner = make_owner(db)
        admin = AdminUser(
            id=2002, username="admin", password_hash="fake", role=AdminRole.ADMIN, is_active=True
        )
        db.add(admin)
        db.commit()

        product = seed_product(db)

        def override_get_db():
            yield db

        app.dependency_overrides[get_db] = override_get_db
        app.dependency_overrides[get_current_admin] = lambda: owner
        owner_client = TestClient(app, raise_server_exceptions=False)

        created = owner_client.post(
            "/api/v1/bot-definitions",
            json={"key": "api3", "product_id": product.id, "owner_password": OWNER_PASSWORD},
        )
        assert created.status_code == 201
        def_id = created.json()["data"]["id"]

        app.dependency_overrides[get_current_admin] = lambda: admin
        admin_client = TestClient(app, raise_server_exceptions=False)
        resp = admin_client.get(f"/api/v1/bot-definitions/{def_id}")
        assert resp.status_code == 200
        assert resp.json()["data"]["key"] == "api3"

        resp = admin_client.post(
            "/api/v1/bot-definitions",
            json={"key": "api4", "product_id": product.id, "owner_password": OWNER_PASSWORD},
        )
        assert resp.status_code == 403

        app.dependency_overrides.clear()