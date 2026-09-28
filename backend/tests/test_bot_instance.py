import os

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")

from datetime import datetime
from sqlalchemy import JSON, MetaData, create_engine, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from sqlalchemy.dialects.postgresql import JSONB

from app.auth.session import get_current_admin
from app.db.session import get_db
from app.main import app
from app.models import (
    AdminRole,
    AdminUser,
    AuditLog,
    BotDefinition,
    BotDefinitionRelease,
    BotInstance,
    BotInstanceOwnership,
    BotInstanceReleaseHistory,
    Customer,
    CommerceOrder,
    CommerceOrderItem,
    CommercePayment,
    CommercePurchase,
    Product,
    ProductPlan,
    ProductOffer,
    RentalEntitlement,
)
from app.schemas.bot_instance import (
    BotInstanceCreate,
    BotInstanceUpdate,
    BotInstanceOwnership as SchemaBotInstanceOwnership,
)
from app.services import bot_instance_service as service


def make_session() -> Session:
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    event.listen(
        engine,
        "connect",
        lambda connection, _: connection.execute("PRAGMA foreign_keys=ON"),
    )

    metadata = MetaData()
    for model in (
        Product,
        ProductPlan,
        ProductOffer,
        CommerceOrder,
        CommerceOrderItem,
        CommercePayment,
        CommercePurchase,
        BotDefinition,
        BotDefinitionRelease,
        Customer,
        BotInstance,
        BotInstanceReleaseHistory,
        AdminUser,
        AuditLog,
        RentalEntitlement,
    ):
        table = model.__table__.to_metadata(metadata)
        for column in table.columns:
            if isinstance(column.type, JSONB):
                column.type = JSON()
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


def seed_definition(db: Session, owner: AdminUser, product: Product, key: str = "def-v1") -> BotDefinition:
    definition = BotDefinition(key=key, product_id=product.id)
    db.add(definition)
    db.commit()
    db.refresh(definition)
    return definition


def seed_release(
    db: Session, owner: AdminUser, definition: BotDefinition, version: str = "1.0.0", is_current: bool = True
) -> BotDefinitionRelease:
    release = BotDefinitionRelease(
        definition_id=definition.id,
        version=version,
        runtime_metadata={},
        is_current=is_current,
    )
    db.add(release)
    db.commit()
    db.refresh(release)
    return release


def seed_customer(db: Session, telegram_user_id: int = 123456) -> Customer:
    customer = Customer(telegram_user_id=telegram_user_id, telegram_username="testuser", is_active=True)
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return customer


def make_owner(db: Session) -> AdminUser:
    owner = AdminUser(
        id=2001,
        username="owner",
        password_hash="fake",
        role=AdminRole.OWNER,
        is_active=True,
    )
    db.add(owner)
    db.commit()
    return owner


def test_instance_creation_customer_ownership() -> None:
    with make_session() as db:
        owner = make_owner(db)
        product = seed_product(db)
        definition = seed_definition(db, owner, product)
        release = seed_release(db, owner, definition)
        customer = seed_customer(db)

        instance = service.create_instance(
            db,
            owner=owner,
            payload=BotInstanceCreate(
                instance_key="inst-cust-1",
                definition_id=definition.id,
                release_id=release.id,
                ownership=SchemaBotInstanceOwnership.CUSTOMER,
                customer_id=customer.id,
            ),
        )
        assert instance.instance_key == "inst-cust-1"
        assert instance.definition_id == definition.id
        assert instance.release_id == release.id
        assert instance.ownership == BotInstanceOwnership.CUSTOMER
        assert instance.customer_id == customer.id
        assert instance.is_active is True

        actions = [
            row.action
            for row in db.query(AuditLog)
            .filter(AuditLog.resource_type == "bot_instance")
            .order_by(AuditLog.id)
            .all()
        ]
        assert actions == ["rental.bot_instance.create"]


def test_instance_creation_internal_ownership() -> None:
    with make_session() as db:
        owner = make_owner(db)
        product = seed_product(db)
        definition = seed_definition(db, owner, product)
        release = seed_release(db, owner, definition)

        instance = service.create_instance(
            db,
            owner=owner,
            payload=BotInstanceCreate(
                instance_key="inst-int-1",
                definition_id=definition.id,
                release_id=release.id,
                ownership=SchemaBotInstanceOwnership.INTERNAL,
                customer_id=None,
            ),
        )
        assert instance.ownership == BotInstanceOwnership.INTERNAL
        assert instance.customer_id is None

        actions = [
            row.action
            for row in db.query(AuditLog)
            .filter(AuditLog.resource_type == "bot_instance")
            .order_by(AuditLog.id)
            .all()
        ]
        assert actions == ["rental.bot_instance.create"]


def test_instance_duplicate_instance_key_rejected() -> None:
    with make_session() as db:
        owner = make_owner(db)
        product = seed_product(db)
        definition = seed_definition(db, owner, product)
        release = seed_release(db, owner, definition)
        customer = seed_customer(db)

        service.create_instance(
            db,
            owner=owner,
            payload=BotInstanceCreate(
                instance_key="dup-key",
                definition_id=definition.id,
                release_id=release.id,
                ownership=SchemaBotInstanceOwnership.CUSTOMER,
                customer_id=customer.id,
            ),
        )
        try:
            service.create_instance(
                db,
                owner=owner,
                payload=BotInstanceCreate(
                    instance_key="dup-key",
                    definition_id=definition.id,
                    release_id=release.id,
                    ownership=SchemaBotInstanceOwnership.INTERNAL,
                ),
            )
            assert False, "expected conflict"
        except service.BotInstanceConflictError:
            pass


def test_instance_invalid_definition_fk_rejected() -> None:
    with make_session() as db:
        owner = make_owner(db)
        customer = seed_customer(db)
        try:
            service.create_instance(
                db,
                owner=owner,
                payload=BotInstanceCreate(
                    instance_key="bad-fk",
                    definition_id=999,
                    ownership=SchemaBotInstanceOwnership.CUSTOMER,
                    customer_id=customer.id,
                ),
            )
            assert False, "expected not found"
        except service.BotInstanceNotFoundError:
            pass


def test_instance_inactive_definition_rejected() -> None:
    with make_session() as db:
        owner = make_owner(db)
        product = seed_product(db)
        definition = seed_definition(db, owner, product)
        definition.is_active = False
        db.commit()
        customer = seed_customer(db)

        try:
            service.create_instance(
                db,
                owner=owner,
                payload=BotInstanceCreate(
                    instance_key="inact-def",
                    definition_id=definition.id,
                    ownership=SchemaBotInstanceOwnership.CUSTOMER,
                    customer_id=customer.id,
                ),
            )
            assert False, "expected validation error"
        except service.BotInstanceValidationError:
            pass


def test_instance_release_belongs_to_different_definition_rejected() -> None:
    with make_session() as db:
        owner = make_owner(db)
        product = seed_product(db)
        other_product = seed_product(db, slug="other-bot", name="Other Bot")
        definition1 = seed_definition(db, owner, product, key="def-1")
        definition2 = seed_definition(db, owner, other_product, key="def-2")
        release2 = seed_release(db, owner, definition2)
        customer = seed_customer(db)

        try:
            service.create_instance(
                db,
                owner=owner,
                payload=BotInstanceCreate(
                    instance_key="bad-rel",
                    definition_id=definition1.id,
                    release_id=release2.id,
                    ownership=SchemaBotInstanceOwnership.CUSTOMER,
                    customer_id=customer.id,
                ),
            )
            assert False, "expected validation error"
        except service.BotInstanceValidationError:
            pass


def test_instance_inactive_release_rejected() -> None:
    with make_session() as db:
        owner = make_owner(db)
        product = seed_product(db)
        definition = seed_definition(db, owner, product)
        release = seed_release(db, owner, definition)
        release.is_active = False
        db.commit()
        customer = seed_customer(db)

        try:
            service.create_instance(
                db,
                owner=owner,
                payload=BotInstanceCreate(
                    instance_key="inact-rel",
                    definition_id=definition.id,
                    release_id=release.id,
                    ownership=SchemaBotInstanceOwnership.CUSTOMER,
                    customer_id=customer.id,
                ),
            )
            assert False, "expected validation error"
        except service.BotInstanceValidationError:
            pass


def test_instance_customer_must_exist_and_be_active() -> None:
    with make_session() as db:
        owner = make_owner(db)
        product = seed_product(db)
        definition = seed_definition(db, owner, product)
        release = seed_release(db, owner, definition)

        try:
            service.create_instance(
                db,
                owner=owner,
                payload=BotInstanceCreate(
                    instance_key="no-cust",
                    definition_id=definition.id,
                    release_id=release.id,
                    ownership=SchemaBotInstanceOwnership.CUSTOMER,
                    customer_id=99999,
                ),
            )
            assert False, "expected validation error"
        except service.BotInstanceValidationError:
            pass

        customer = seed_customer(db)
        customer.is_active = False
        db.commit()
        try:
            service.create_instance(
                db,
                owner=owner,
                payload=BotInstanceCreate(
                    instance_key="inact-cust",
                    definition_id=definition.id,
                    release_id=release.id,
                    ownership=SchemaBotInstanceOwnership.CUSTOMER,
                    customer_id=customer.id,
                ),
            )
            assert False, "expected validation error"
        except service.BotInstanceValidationError:
            pass


def test_instance_ownership_customer_requires_customer_id() -> None:
    from pydantic import ValidationError

    try:
        BotInstanceCreate(
            instance_key="test",
            definition_id=1,
            ownership=SchemaBotInstanceOwnership.CUSTOMER,
            customer_id=None,
        )
        assert False, "expected validation error"
    except ValidationError:
        pass


def test_instance_ownership_internal_forbids_customer_id() -> None:
    from pydantic import ValidationError

    try:
        BotInstanceCreate(
            instance_key="test",
            definition_id=1,
            ownership=SchemaBotInstanceOwnership.INTERNAL,
            customer_id=123,
        )
        assert False, "expected validation error"
    except ValidationError:
        pass


def test_instance_lifecycle_activation_audited_once() -> None:
    with make_session() as db:
        owner = make_owner(db)
        product = seed_product(db)
        definition = seed_definition(db, owner, product)
        release = seed_release(db, owner, definition)
        customer = seed_customer(db)

        instance = service.create_instance(
            db,
            owner=owner,
            payload=BotInstanceCreate(
                instance_key="lifecycle-1",
                definition_id=definition.id,
                release_id=release.id,
                ownership=SchemaBotInstanceOwnership.CUSTOMER,
                customer_id=customer.id,
            ),
        )
        assert instance.is_active is True

        instance, changed = service.update_instance(
            db,
            owner=owner,
            instance=instance,
            payload=BotInstanceUpdate(is_active=False),
        )
        assert changed is True
        assert instance.is_active is False

        instance, changed = service.update_instance(
            db,
            owner=owner,
            instance=instance,
            payload=BotInstanceUpdate(is_active=True),
        )
        assert changed is True
        assert instance.is_active is True

        instance, changed = service.update_instance(
            db,
            owner=owner,
            instance=instance,
            payload=BotInstanceUpdate(is_active=True),
        )
        assert changed is False

        actions = [
            row.action
            for row in db.query(AuditLog)
            .filter(AuditLog.resource_type == "bot_instance")
            .order_by(AuditLog.id)
            .all()
        ]
        assert actions == [
            "rental.bot_instance.create",
            "rental.bot_instance.deactivate",
            "rental.bot_instance.activate",
        ]


def test_instance_list_filters() -> None:
    with make_session() as db:
        owner = make_owner(db)
        product = seed_product(db)
        other_product = seed_product(db, slug="other-bot", name="Other Bot")
        definition1 = seed_definition(db, owner, product, key="def-a")
        definition2 = seed_definition(db, owner, other_product, key="def-b")
        release = seed_release(db, owner, definition1)
        release2 = seed_release(db, owner, definition2)
        customer1 = seed_customer(db, telegram_user_id=111)
        customer2 = seed_customer(db, telegram_user_id=222)

        service.create_instance(
            db,
            owner=owner,
            payload=BotInstanceCreate(
                instance_key="cust-def1-active",
                definition_id=definition1.id,
                release_id=release.id,
                ownership=SchemaBotInstanceOwnership.CUSTOMER,
                customer_id=customer1.id,
            ),
        )
        inactive_instance = service.create_instance(
            db,
            owner=owner,
            payload=BotInstanceCreate(
                instance_key="cust-def1-inactive",
                definition_id=definition1.id,
                release_id=release.id,
                ownership=SchemaBotInstanceOwnership.CUSTOMER,
                customer_id=customer1.id,
            ),
        )
        service.update_instance(
            db,
            owner=owner,
            instance=inactive_instance,
            payload=BotInstanceUpdate(is_active=False),
        )
        service.create_instance(
            db,
            owner=owner,
            payload=BotInstanceCreate(
                instance_key="cust-def2-active",
                definition_id=definition2.id,
                release_id=release2.id,
                ownership=SchemaBotInstanceOwnership.CUSTOMER,
                customer_id=customer2.id,
            ),
        )
        service.create_instance(
            db,
            owner=owner,
            payload=BotInstanceCreate(
                instance_key="internal-def1",
                definition_id=definition1.id,
                release_id=release.id,
                ownership=SchemaBotInstanceOwnership.INTERNAL,
            ),
        )

        all_instances = service.list_instances(db)
        assert len(all_instances) == 4

        customer_filtered = service.list_instances(db, customer_id=customer1.id)
        assert len(customer_filtered) == 2
        assert all(i.customer_id == customer1.id for i in customer_filtered)

        def_filtered = service.list_instances(db, definition_id=definition1.id)
        assert len(def_filtered) == 3
        assert all(i.definition_id == definition1.id for i in def_filtered)

        ownership_filtered = service.list_instances(db, ownership="internal")
        assert len(ownership_filtered) == 1
        assert ownership_filtered[0].ownership == BotInstanceOwnership.INTERNAL

        active_filtered = service.list_instances(db, is_active=True)
        assert len(active_filtered) == 3

        combined = service.list_instances(
            db, ownership="customer", customer_id=customer1.id, definition_id=definition1.id, is_active=True
        )
        assert len(combined) == 1
        assert combined[0].instance_key == "cust-def1-active"


def test_instance_multiple_same_customer_definition_allowed() -> None:
    with make_session() as db:
        owner = make_owner(db)
        product = seed_product(db)
        definition = seed_definition(db, owner, product)
        release = seed_release(db, owner, definition)
        customer = seed_customer(db)

        inst1 = service.create_instance(
            db,
            owner=owner,
            payload=BotInstanceCreate(
                instance_key="multi-1",
                definition_id=definition.id,
                release_id=release.id,
                ownership=SchemaBotInstanceOwnership.CUSTOMER,
                customer_id=customer.id,
            ),
        )
        inst2 = service.create_instance(
            db,
            owner=owner,
            payload=BotInstanceCreate(
                instance_key="multi-2",
                definition_id=definition.id,
                release_id=release.id,
                ownership=SchemaBotInstanceOwnership.CUSTOMER,
                customer_id=customer.id,
            ),
        )
        assert inst1.instance_key == "multi-1"
        assert inst2.instance_key == "multi-2"
        assert inst1.definition_id == inst2.definition_id
        assert inst1.customer_id == inst2.customer_id


def test_instance_release_optional() -> None:
    with make_session() as db:
        owner = make_owner(db)
        product = seed_product(db)
        definition = seed_definition(db, owner, product)
        customer = seed_customer(db)

        instance = service.create_instance(
            db,
            owner=owner,
            payload=BotInstanceCreate(
                instance_key="no-rel",
                definition_id=definition.id,
                release_id=None,
                ownership=SchemaBotInstanceOwnership.CUSTOMER,
                customer_id=customer.id,
            ),
        )
        assert instance.release_id is None
        assert instance.instance_key == "no-rel"


def test_instance_internal_can_have_release() -> None:
    with make_session() as db:
        owner = make_owner(db)
        product = seed_product(db)
        definition = seed_definition(db, owner, product)
        release = seed_release(db, owner, definition)

        instance = service.create_instance(
            db,
            owner=owner,
            payload=BotInstanceCreate(
                instance_key="int-with-rel",
                definition_id=definition.id,
                release_id=release.id,
                ownership=SchemaBotInstanceOwnership.INTERNAL,
            ),
        )
        assert instance.release_id == release.id
        assert instance.ownership == BotInstanceOwnership.INTERNAL
        assert instance.customer_id is None


def test_integrity_error_duplicate_race_caught_as_conflict() -> None:
    from sqlalchemy.exc import IntegrityError

    with make_session() as db:
        owner = make_owner(db)
        product = seed_product(db)
        definition = seed_definition(db, owner, product)
        release = seed_release(db, owner, definition)
        customer = seed_customer(db)

        inst = BotInstance(
            instance_key="race-key",
            definition_id=definition.id,
            release_id=release.id,
            ownership=BotInstanceOwnership.CUSTOMER,
            customer_id=customer.id,
        )
        db.add(inst)
        db.flush()
        db.expunge_all()

        try:
            service.create_instance(
                db,
                owner=owner,
                payload=BotInstanceCreate(
                    instance_key="race-key",
                    definition_id=definition.id,
                    release_id=release.id,
                    ownership=SchemaBotInstanceOwnership.CUSTOMER,
                    customer_id=customer.id,
                ),
            )
            assert False, "expected conflict"
        except service.BotInstanceConflictError:
            pass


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
        definition = seed_definition(db, owner, product)
        release = seed_release(db, owner, definition)
        customer = seed_customer(db)

        def override_get_db():
            yield db

        app.dependency_overrides[get_db] = override_get_db

        owner_client = TestClient(app, raise_server_exceptions=False)
        app.dependency_overrides[get_current_admin] = lambda: owner
        resp = owner_client.post(
            "/api/v1/bot-instances",
            json={
                "instance_key": "api-create-owner",
                "definition_id": definition.id,
                "release_id": release.id,
                "ownership": "customer",
                "customer_id": customer.id,
            },
        )
        assert resp.status_code == 201, resp.text
        instance_id = resp.json()["data"]["id"]

        resp = owner_client.post(
            f"/api/v1/bot-instances/{instance_id}/lifecycle",
            json={"is_active": False},
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["data"] == {
            "id": instance_id,
            "is_active": False,
            "changed": True,
        }

        resp = owner_client.post(
            f"/api/v1/bot-instances/{instance_id}/lifecycle",
            json={"is_active": False},
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["data"]["changed"] is False

        app.dependency_overrides[get_current_admin] = lambda: admin
        admin_client = TestClient(app, raise_server_exceptions=False)
        resp = admin_client.post(
            "/api/v1/bot-instances",
            json={
                "instance_key": "api-create-admin",
                "definition_id": definition.id,
                "release_id": release.id,
                "ownership": "customer",
                "customer_id": customer.id,
            },
        )
        assert resp.status_code == 403

        resp = admin_client.post(
            f"/api/v1/bot-instances/{instance_id}/lifecycle",
            json={"is_active": True},
        )
        assert resp.status_code == 403

        app.dependency_overrides.clear()


def test_api_read_allows_admin() -> None:
    from fastapi.testclient import TestClient

    with make_session() as db:
        owner = make_owner(db)
        admin = AdminUser(
            id=2002, username="admin", password_hash="fake", role=AdminRole.ADMIN, is_active=True
        )
        db.add(admin)
        db.commit()

        product = seed_product(db)
        definition = seed_definition(db, owner, product)
        release = seed_release(db, owner, definition)
        customer = seed_customer(db)

        def override_get_db():
            yield db

        app.dependency_overrides[get_db] = override_get_db
        app.dependency_overrides[get_current_admin] = lambda: owner
        owner_client = TestClient(app, raise_server_exceptions=False)

        created = owner_client.post(
            "/api/v1/bot-instances",
            json={
                "instance_key": "api-read-test",
                "definition_id": definition.id,
                "release_id": release.id,
                "ownership": "customer",
                "customer_id": customer.id,
            },
        )
        assert created.status_code == 201
        inst_id = created.json()["data"]["id"]

        app.dependency_overrides[get_current_admin] = lambda: admin
        admin_client = TestClient(app, raise_server_exceptions=False)
        resp = admin_client.get(f"/api/v1/bot-instances/{inst_id}")
        assert resp.status_code == 200
        assert resp.json()["data"]["instance_key"] == "api-read-test"

        resp = admin_client.get("/api/v1/bot-instances")
        assert resp.status_code == 200
        assert any(i["instance_key"] == "api-read-test" for i in resp.json()["data"])

        app.dependency_overrides.clear()


def test_api_list_filters() -> None:
    from fastapi.testclient import TestClient

    with make_session() as db:
        owner = make_owner(db)
        product = seed_product(db)
        definition = seed_definition(db, owner, product)
        release = seed_release(db, owner, definition)
        customer = seed_customer(db)

        def override_get_db():
            yield db

        app.dependency_overrides[get_db] = override_get_db
        app.dependency_overrides[get_current_admin] = lambda: owner
        client = TestClient(app, raise_server_exceptions=False)

        client.post(
            "/api/v1/bot-instances",
            json={
                "instance_key": "filter-test-1",
                "definition_id": definition.id,
                "release_id": release.id,
                "ownership": "customer",
                "customer_id": customer.id,
            },
        )
        client.post(
            "/api/v1/bot-instances",
            json={
                "instance_key": "filter-test-2",
                "definition_id": definition.id,
                "release_id": release.id,
                "ownership": "internal",
            },
        )

        resp = client.get("/api/v1/bot-instances?ownership=customer")
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert len(data) == 1
        assert data[0]["ownership"] == "customer"

        resp = client.get("/api/v1/bot-instances?ownership=internal")
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert len(data) == 1
        assert data[0]["ownership"] == "internal"

        resp = client.get(f"/api/v1/bot-instances?customer_id={customer.id}")
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert len(data) == 1
        assert data[0]["customer_id"] == customer.id

        resp = client.get(f"/api/v1/bot-instances?definition_id={definition.id}")
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert len(data) == 2

        resp = client.get("/api/v1/bot-instances?is_active=true")
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert len(data) == 2

        app.dependency_overrides.clear()


def test_api_detail_includes_related_data() -> None:
    from fastapi.testclient import TestClient

    with make_session() as db:
        owner = make_owner(db)
        product = seed_product(db)
        definition = seed_definition(db, owner, product)
        release = seed_release(db, owner, definition)
        customer = seed_customer(db, telegram_user_id=987654)

        def override_get_db():
            yield db

        app.dependency_overrides[get_db] = override_get_db
        app.dependency_overrides[get_current_admin] = lambda: owner
        client = TestClient(app, raise_server_exceptions=False)

        created = client.post(
            "/api/v1/bot-instances",
            json={
                "instance_key": "detail-test",
                "definition_id": definition.id,
                "release_id": release.id,
                "ownership": "customer",
                "customer_id": customer.id,
            },
        )
        assert created.status_code == 201
        inst_id = created.json()["data"]["id"]

        resp = client.get(f"/api/v1/bot-instances/{inst_id}")
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert data["instance_key"] == "detail-test"
        assert data["definition_key"] == definition.key
        assert data["release_version"] == release.version
        assert data["ownership"] == "customer"
        assert data["customer_telegram_user_id"] == 987654
        assert data["customer_telegram_username"] == "testuser"

        app.dependency_overrides.clear()


def test_api_anonymous_denied() -> None:
    from fastapi.testclient import TestClient

    with make_session() as db:
        product = seed_product(db)
        definition = seed_definition(db, make_owner(db), product)

        def override_get_db():
            yield db

        app.dependency_overrides[get_db] = override_get_db
        client = TestClient(app, raise_server_exceptions=False)

        resp = client.get("/api/v1/bot-instances")
        assert resp.status_code == 401

        resp = client.post(
            "/api/v1/bot-instances",
            json={
                "instance_key": "anon",
                "definition_id": definition.id,
                "ownership": "internal",
            },
        )
        assert resp.status_code == 401

        app.dependency_overrides.clear()


def test_release_assignment_history_and_idempotency() -> None:
    with make_session() as db:
        owner = make_owner(db)
        definition = seed_definition(db, owner, seed_product(db))
        first = seed_release(db, owner, definition, version="1.0.0")
        second = seed_release(
            db, owner, definition, version="2.0.0", is_current=False
        )
        instance = service.create_instance(
            db,
            owner=owner,
            payload=BotInstanceCreate(
                instance_key="release-history",
                definition_id=definition.id,
                release_id=first.id,
                ownership=SchemaBotInstanceOwnership.INTERNAL,
            ),
        )

        _, selected, changed = service.assign_release(
            db, owner=owner, instance_id=instance.id, release_id=second.id
        )
        assert selected.id == second.id
        assert changed is True

        _, selected, changed = service.assign_release(
            db, owner=owner, instance_id=instance.id, release_id=second.id
        )
        assert selected.id == second.id
        assert changed is False

        history = service.list_release_history(db, instance_id=instance.id)
        assert [(row.from_release_id, row.to_release_id) for row in history] == [
            (None, first.id),
            (first.id, second.id),
        ]
        assert all(row.definition_id == definition.id for row in history)
        assert all(row.changed_by_admin_id == owner.id for row in history)
        assert [row.id for row in history] == sorted(row.id for row in history)

        release_audits = db.query(AuditLog).filter(
            AuditLog.action == "rental.bot_instance.release.assign"
        ).all()
        assert len(release_audits) == 1


def test_release_assignment_rejects_inactive_and_other_definition() -> None:
    with make_session() as db:
        owner = make_owner(db)
        definition = seed_definition(db, owner, seed_product(db))
        selected = seed_release(db, owner, definition)
        instance = service.create_instance(
            db,
            owner=owner,
            payload=BotInstanceCreate(
                instance_key="safe-selection",
                definition_id=definition.id,
                release_id=selected.id,
                ownership=SchemaBotInstanceOwnership.INTERNAL,
            ),
        )
        inactive = seed_release(
            db, owner, definition, version="1.1.0", is_current=False
        )
        inactive.is_active = False
        db.commit()

        try:
            service.assign_release(
                db, owner=owner, instance_id=instance.id, release_id=inactive.id
            )
            assert False, "expected inactive release rejection"
        except service.BotInstanceValidationError:
            db.rollback()

        other_product = seed_product(db, slug="other-bot", name="Other Bot")
        other_definition = seed_definition(
            db, owner, other_product, key="other-definition"
        )
        other_release = seed_release(db, owner, other_definition)
        try:
            service.assign_release(
                db,
                owner=owner,
                instance_id=instance.id,
                release_id=other_release.id,
            )
            assert False, "expected cross-definition release rejection"
        except service.BotInstanceValidationError:
            db.rollback()

        assert service.get_instance(db, instance.id).release_id == selected.id


def test_database_rejects_cross_definition_instance_release() -> None:
    with make_session() as db:
        owner = make_owner(db)
        first_definition = seed_definition(db, owner, seed_product(db))
        second_definition = seed_definition(
            db,
            owner,
            seed_product(db, slug="second-bot", name="Second Bot"),
            key="second-definition",
        )
        wrong_release = seed_release(db, owner, second_definition)

        db.add(
            BotInstance(
                instance_key="db-mismatch",
                definition_id=first_definition.id,
                release_id=wrong_release.id,
                ownership=BotInstanceOwnership.INTERNAL,
                customer_id=None,
            )
        )
        try:
            db.commit()
            assert False, "expected composite FK violation"
        except IntegrityError:
            db.rollback()


def test_database_accepts_same_definition_instance_release() -> None:
    with make_session() as db:
        owner = make_owner(db)
        definition = seed_definition(db, owner, seed_product(db))
        release = seed_release(db, owner, definition)
        instance = BotInstance(
            instance_key="db-valid",
            definition_id=definition.id,
            release_id=release.id,
            ownership=BotInstanceOwnership.INTERNAL,
            customer_id=None,
        )
        db.add(instance)
        db.commit()
        assert instance.release_id == release.id


def test_database_rejects_cross_definition_history_release() -> None:
    with make_session() as db:
        owner = make_owner(db)
        first_definition = seed_definition(db, owner, seed_product(db))
        first_release = seed_release(db, owner, first_definition)
        instance = service.create_instance(
            db,
            owner=owner,
            payload=BotInstanceCreate(
                instance_key="history-db-mismatch",
                definition_id=first_definition.id,
                release_id=first_release.id,
                ownership=SchemaBotInstanceOwnership.INTERNAL,
            ),
        )
        second_definition = seed_definition(
            db,
            owner,
            seed_product(db, slug="history-other", name="History Other"),
            key="history-other-definition",
        )
        wrong_release = seed_release(db, owner, second_definition)
        db.add(
            BotInstanceReleaseHistory(
                bot_instance_id=instance.id,
                definition_id=first_definition.id,
                from_release_id=first_release.id,
                to_release_id=wrong_release.id,
                changed_by_admin_id=owner.id,
            )
        )
        try:
            db.commit()
            assert False, "expected history composite FK violation"
        except IntegrityError:
            db.rollback()


def test_api_release_drift_states_and_current_change_does_not_move_instance() -> None:
    from fastapi.testclient import TestClient

    with make_session() as db:
        owner = make_owner(db)
        definition = seed_definition(db, owner, seed_product(db))
        current = seed_release(db, owner, definition)
        other = seed_release(db, owner, definition, version="2.0.0", is_current=False)

        def override_get_db():
            yield db

        app.dependency_overrides[get_db] = override_get_db
        app.dependency_overrides[get_current_admin] = lambda: owner
        client = TestClient(app, raise_server_exceptions=False)

        unassigned = client.post(
            "/api/v1/bot-instances",
            json={
                "instance_key": "drift-unassigned",
                "definition_id": definition.id,
                "ownership": "internal",
            },
        )
        assert unassigned.status_code == 201, unassigned.text
        assert unassigned.json()["data"]["release_state"] == "UNASSIGNED"

        assigned = client.post(
            "/api/v1/bot-instances",
            json={
                "instance_key": "drift-current",
                "definition_id": definition.id,
                "release_id": current.id,
                "ownership": "internal",
            },
        )
        assert assigned.status_code == 201, assigned.text
        instance_id = assigned.json()["data"]["id"]
        assert assigned.json()["data"]["release_state"] == "CURRENT"

        current.is_current = False
        other.is_current = True
        db.commit()
        response = client.get(f"/api/v1/bot-instances/{instance_id}")
        assert response.status_code == 200
        assert response.json()["data"]["release_id"] == current.id
        assert response.json()["data"]["current_release_id"] == other.id
        assert response.json()["data"]["release_state"] == "NON_CURRENT"

        current.is_active = False
        db.commit()
        response = client.get(f"/api/v1/bot-instances/{instance_id}")
        assert response.json()["data"]["release_state"] == "INACTIVE_SELECTED"

        app.dependency_overrides.clear()


def test_api_owner_assigns_release_admin_reads_but_cannot_mutate() -> None:
    from fastapi.testclient import TestClient

    with make_session() as db:
        owner = make_owner(db)
        admin = AdminUser(
            id=2002,
            username="readonly-admin",
            password_hash="fake",
            role=AdminRole.ADMIN,
            is_active=True,
        )
        db.add(admin)
        db.commit()
        definition = seed_definition(db, owner, seed_product(db))
        first = seed_release(db, owner, definition)
        second = seed_release(db, owner, definition, version="2.0.0", is_current=False)

        def override_get_db():
            yield db

        app.dependency_overrides[get_db] = override_get_db
        app.dependency_overrides[get_current_admin] = lambda: owner
        client = TestClient(app, raise_server_exceptions=False)
        created = client.post(
            "/api/v1/bot-instances",
            json={
                "instance_key": "api-release-role",
                "definition_id": definition.id,
                "release_id": first.id,
                "ownership": "internal",
            },
        )
        assert created.status_code == 201, created.text
        instance_id = created.json()["data"]["id"]

        changed = client.post(
            f"/api/v1/bot-instances/{instance_id}/release",
            json={"release_id": second.id},
        )
        assert changed.status_code == 200, changed.text
        assert changed.json()["data"]["changed"] is True

        app.dependency_overrides[get_current_admin] = lambda: admin
        denied = client.post(
            f"/api/v1/bot-instances/{instance_id}/release",
            json={"release_id": first.id},
        )
        assert denied.status_code == 403
        history = client.get(
            f"/api/v1/bot-instances/{instance_id}/release-history"
        )
        assert history.status_code == 200
        assert [row["to_release_id"] for row in history.json()["data"]] == [
            first.id,
            second.id,
        ]

        app.dependency_overrides.clear()


if __name__ == "__main__":
    import pytest

    pytest.main([__file__, "-v"])
