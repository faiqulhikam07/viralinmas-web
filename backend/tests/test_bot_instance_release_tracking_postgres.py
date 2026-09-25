"""Opt-in PostgreSQL constraint/locking proof for RENT-003."""

import os
import threading
from urllib.parse import urlsplit

import pytest

if os.getenv("BOT_INSTANCE_RELEASE_POSTGRES_TEST") != "1":
    pytest.skip(
        "Bot instance release PostgreSQL test requires explicit opt-in.",
        allow_module_level=True,
    )
if os.getenv("APP_ENV") != "test":
    raise RuntimeError("APP_ENV harus persis 'test'.")

from sqlalchemy import create_engine, func, select  # noqa: E402
from sqlalchemy.exc import IntegrityError  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.models import (  # noqa: E402
    AdminRole,
    AdminUser,
    AuditLog,
    BotDefinition,
    BotDefinitionRelease,
    BotInstance,
    BotInstanceOwnership,
    BotInstanceReleaseHistory,
    Product,
)
from app.schemas.bot_instance import (  # noqa: E402
    BotInstanceCreate,
    BotInstanceOwnership as SchemaBotInstanceOwnership,
)
from app.services.bot_instance_service import assign_release, create_instance  # noqa: E402


DATABASE_URL = os.getenv("DATABASE_URL", "")
parts = urlsplit(DATABASE_URL.replace("postgresql+psycopg", "http", 1))
database_name = parts.path.lstrip("/").lower()
if not DATABASE_URL.startswith("postgresql+psycopg"):
    raise RuntimeError("DATABASE_URL harus memakai postgresql+psycopg.")
if parts.hostname not in {"127.0.0.1", "localhost", "::1"}:
    raise RuntimeError("PostgreSQL RENT-003 test hanya boleh loopback.")
if not database_name.endswith("_test"):
    raise RuntimeError("Database RENT-003 harus bernama *_test.")
if any(fragment in database_name for fragment in ("prod", "live", "staging")):
    raise RuntimeError("Database RENT-003 terlihat non-disposable.")

PREFIX = f"rent003-{os.getpid()}"


def seed(db: Session) -> tuple[AdminUser, BotDefinition, BotDefinitionRelease, BotDefinitionRelease]:
    owner = AdminUser(
        username=f"{PREFIX}-owner",
        password_hash="test-only",
        role=AdminRole.OWNER,
        is_active=True,
    )
    product = Product(
        slug=f"{PREFIX}-product",
        name="RENT-003 Product",
        is_active=True,
    )
    db.add_all([owner, product])
    db.flush()
    definition = BotDefinition(
        key=f"{PREFIX}-definition",
        product_id=product.id,
        is_active=True,
    )
    db.add(definition)
    db.flush()
    first = BotDefinitionRelease(
        definition_id=definition.id,
        version="1.0.0",
        runtime_metadata={},
        is_current=True,
        is_active=True,
    )
    second = BotDefinitionRelease(
        definition_id=definition.id,
        version="2.0.0",
        runtime_metadata={},
        is_current=False,
        is_active=True,
    )
    db.add_all([first, second])
    db.commit()
    return owner, definition, first, second


def cleanup(engine) -> None:
    with Session(engine) as db:
        definition_ids = list(
            db.scalars(
                select(BotDefinition.id).where(BotDefinition.key.like(f"{PREFIX}%"))
            ).all()
        )
        instance_ids = list(
            db.scalars(
                select(BotInstance.id).where(
                    BotInstance.definition_id.in_(definition_ids)
                )
            ).all()
        ) if definition_ids else []
        if instance_ids:
            db.query(BotInstanceReleaseHistory).filter(
                BotInstanceReleaseHistory.bot_instance_id.in_(instance_ids)
            ).delete(synchronize_session=False)
            db.query(AuditLog).filter(
                AuditLog.resource_type == "bot_instance",
                AuditLog.resource_id.in_([str(value) for value in instance_ids]),
            ).delete(synchronize_session=False)
            db.query(BotInstance).filter(BotInstance.id.in_(instance_ids)).delete(
                synchronize_session=False
            )
        if definition_ids:
            db.query(BotDefinitionRelease).filter(
                BotDefinitionRelease.definition_id.in_(definition_ids)
            ).delete(synchronize_session=False)
            product_ids = list(
                db.scalars(
                    select(BotDefinition.product_id).where(
                        BotDefinition.id.in_(definition_ids)
                    )
                ).all()
            )
            db.query(BotDefinition).filter(BotDefinition.id.in_(definition_ids)).delete(
                synchronize_session=False
            )
            db.query(Product).filter(Product.id.in_(product_ids)).delete(
                synchronize_session=False
            )
        db.query(AdminUser).filter(AdminUser.username.like(f"{PREFIX}%")).delete(
            synchronize_session=False
        )
        db.commit()


def test_postgres_composite_fk_rejects_cross_definition_release() -> None:
    engine = create_engine(DATABASE_URL)
    try:
        with Session(engine) as db:
            owner, definition, _, _ = seed(db)
            other_product = Product(
                slug=f"{PREFIX}-other-product",
                name="Other Product",
                is_active=True,
            )
            db.add(other_product)
            db.flush()
            other_definition = BotDefinition(
                key=f"{PREFIX}-other-definition",
                product_id=other_product.id,
                is_active=True,
            )
            db.add(other_definition)
            db.flush()
            other_release = BotDefinitionRelease(
                definition_id=other_definition.id,
                version="1.0.0",
                runtime_metadata={},
                is_current=True,
                is_active=True,
            )
            db.add(other_release)
            db.flush()
            db.add(
                BotInstance(
                    instance_key=f"{PREFIX}-mismatch",
                    definition_id=definition.id,
                    release_id=other_release.id,
                    ownership=BotInstanceOwnership.INTERNAL,
                    customer_id=None,
                )
            )
            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()
            assert owner.id > 0
    finally:
        cleanup(engine)
        engine.dispose()


def test_postgres_concurrent_same_target_is_one_transition() -> None:
    engine = create_engine(DATABASE_URL)
    try:
        with Session(engine) as db:
            owner, definition, first, second = seed(db)
            instance = create_instance(
                db,
                owner=owner,
                payload=BotInstanceCreate(
                    instance_key=f"{PREFIX}-concurrent",
                    definition_id=definition.id,
                    release_id=first.id,
                    ownership=SchemaBotInstanceOwnership.INTERNAL,
                ),
            )
            owner_id = owner.id
            instance_id = instance.id
            second_id = second.id

        barrier = threading.Barrier(2)
        results: list[bool | str] = []

        def assign() -> None:
            try:
                with Session(engine) as db:
                    owner = db.get(AdminUser, owner_id)
                    barrier.wait(timeout=30)
                    _, _, changed = assign_release(
                        db,
                        owner=owner,
                        instance_id=instance_id,
                        release_id=second_id,
                    )
                    results.append(changed)
            except Exception as exc:  # pragma: no cover - surfaced in assertion
                results.append(f"error:{type(exc).__name__}")

        threads = [threading.Thread(target=assign) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)

        assert sorted(results, key=str) == [False, True], results
        with Session(engine) as db:
            assert db.get(BotInstance, instance_id).release_id == second_id
            assert (
                db.scalar(
                    select(func.count())
                    .select_from(BotInstanceReleaseHistory)
                    .where(
                        BotInstanceReleaseHistory.bot_instance_id == instance_id
                    )
                )
                == 2
            )
    finally:
        cleanup(engine)
        engine.dispose()


def test_postgres_deactivation_committed_before_new_assignment_is_rejected() -> None:
    """CASE A: assignment after deactivation commit must fail."""
    from app.schemas.bot_definition import BotReleaseUpdate
    from app.services.bot_definition_service import update_release

    engine = create_engine(DATABASE_URL)
    try:
        with Session(engine) as db:
            owner, definition, first, second = seed(db)
            owner_id = owner.id
            first_id = first.id
            second_id = second.id
            create_instance(
                db,
                owner=owner,
                payload=BotInstanceCreate(
                    instance_key=f"{PREFIX}-serial-case-a",
                    definition_id=definition.id,
                    release_id=first.id,
                    ownership=SchemaBotInstanceOwnership.INTERNAL,
                ),
            )
            instance_id = db.scalar(
                select(BotInstance.id).where(
                    BotInstance.instance_key == f"{PREFIX}-serial-case-a"
                )
            )

        with Session(engine) as db:
            owner = db.get(AdminUser, owner_id)
            release = db.get(BotDefinitionRelease, second_id)
            update_release(
                db,
                owner=owner,
                release=release,
                payload=BotReleaseUpdate(is_active=False),
            )

        with Session(engine) as db:
            owner = db.get(AdminUser, owner_id)
            with pytest.raises(Exception) as excinfo:
                assign_release(
                    db,
                    owner=owner,
                    instance_id=instance_id,
                    release_id=second_id,
                )
            db.rollback()
            assert "aktif" in str(excinfo.value).lower()
        with Session(engine) as db:
            assert db.get(BotInstance, instance_id).release_id == first_id
    finally:
        cleanup(engine)
        engine.dispose()


def test_postgres_assignment_holding_release_lock_serializes_deactivation() -> None:
    """CASE B: assignment holding the lock wins; deactivation lands after commit."""
    import time

    from app.schemas.bot_definition import BotReleaseUpdate
    from app.services.bot_definition_service import update_release

    engine = create_engine(DATABASE_URL, isolation_level="READ COMMITTED")
    try:
        with Session(engine) as db:
            owner, definition, first, second = seed(db)
            owner_id = owner.id
            instance_id = create_instance(
                db,
                owner=owner,
                payload=BotInstanceCreate(
                    instance_key=f"{PREFIX}-serial-case-b",
                    definition_id=definition.id,
                    release_id=first.id,
                    ownership=SchemaBotInstanceOwnership.INTERNAL,
                ),
            ).id
            second_id = second.id

        ready = threading.Event()
        results: dict[str, object] = {}

        def run_assignment() -> None:
            with Session(engine) as db:
                owner = db.get(AdminUser, owner_id)
                locked = db.scalar(
                    select(BotDefinitionRelease)
                    .where(BotDefinitionRelease.id == second_id)
                    .with_for_update()
                )
                assert locked is not None and locked.is_active
                ready.set()
                time.sleep(1.5)
                instance, _, changed = assign_release(
                    db,
                    owner=owner,
                    instance_id=instance_id,
                    release_id=second_id,
                )
                results["changed"] = changed
                results["release_id"] = instance.release_id

        def run_deactivation() -> None:
            ready.wait(timeout=30)
            with Session(engine) as db:
                owner = db.get(AdminUser, owner_id)
                release = db.get(BotDefinitionRelease, second_id)
                update_release(
                    db,
                    owner=owner,
                    release=release,
                    payload=BotReleaseUpdate(is_active=False),
                )
                results["deactivated"] = True

        t_assign = threading.Thread(target=run_assignment)
        t_deact = threading.Thread(target=run_deactivation)
        t_assign.start()
        t_deact.start()
        t_assign.join(timeout=30)
        t_deact.join(timeout=30)

        assert not t_assign.is_alive(), "assignment thread hung"
        assert not t_deact.is_alive(), "deactivation thread hung"
        assert results.get("changed") is True, results
        assert results.get("deactivated") is True, results
        with Session(engine) as db:
            instance = db.get(BotInstance, instance_id)
            assert instance.release_id == results.get("release_id") == second_id
            release = db.get(BotDefinitionRelease, second_id)
            assert release.is_active is False
    finally:
        cleanup(engine)
        engine.dispose()
