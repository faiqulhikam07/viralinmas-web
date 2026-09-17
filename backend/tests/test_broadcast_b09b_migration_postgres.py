"""B09B migration rehearsal (real PostgreSQL).

Proves, on a disposable schema of a DEDICATED LOCAL
test database:

A. upgrade to head works
B. pending/package rows can be inserted
C. a downgrade that would cross the B09B boundary
   REFUSES safely while such rows exist
D. the refusing B09B step protects ITS OWN schema and
   data: the revision stops at the B09B revision, its
   column and both constraints survive, and no row is
   deleted
E. removing the test rows allows the downgrade
F. downgrade succeeds
G. upgrade to head succeeds again

The rehearsal runs the REAL Alembic revision scripts
programmatically.

Cross-revision downgrade is NOT atomic (proven here)
----------------------------------------------------
The rehearsal enables ``transaction_per_migration``, so
``downgrade(PREVIOUS_REVISION)`` from head runs the
newer revisions' downgrades FIRST, each committing in
its own transaction, and only then reaches the B09B step.
When the B09B guard refuses, the revisions ABOVE B09B
have already been committed away:

* the revision is left at the B09B revision
  (``B09B_REVISION``), not at head;
* the tables introduced by the newer milestones are gone;
* the B09B step's own column, constraints and rows are
  untouched, because its guard aborts before its DDL.

That is the real, asserted behaviour below. It is not a
B09B defect: the guard can only protect its own step.
``B09B_REVISION`` and ``PREVIOUS_REVISION`` are fixed
historical revisions, so the rehearsal keeps its meaning
as later milestones append revisions; the live head is
always resolved from the Alembic migration metadata and
is never hardcoded.

Same-connection isolation (Blocker B09B #5)
-------------------------------------------
The rehearsal used to verify ``SHOW search_path`` /
``current_schema()`` on one connection while Alembic
opened a DIFFERENT connection in ``migrations/env.py``.
The connection proven safe was therefore not necessarily
the one running DDL.

Now the harness:

1. opens the SINGLE migration connection;
2. pins its SESSION ``search_path`` explicitly
   (``SET search_path TO "<owned>"``) on that connection;
3. verifies, on THAT connection, ``SHOW search_path``,
   ``current_schema()``, the exact owned schema, and that
   ``public`` is absent;
4. captures its identity while still read-only:
   ``pg_backend_pid()``, ``id(connection)``, and the
   transaction branch;
5. puts THAT SAME object into
   ``config.attributes["connection"]``;
6. calls ``command.upgrade()`` / ``command.downgrade()``;
7. re-reads the identity AFTER the migration and proves
   object id + backend pid + effective schema are
   unchanged;
8. proves ``migrations/env.py`` actually consumed the
   supplied object (its own registry records it).

A replacement connection fails step 7/8: different
``id()``, different backend pid, absent from env.py's
registry.

Safety model
------------
Identical to ``test_broadcast_b09b_postgres.py``:
``assert_safe_local_test_database()`` runs BEFORE any
DDL, and it requires the mandatory
``B09B_POSTGRES_TEST_HOST`` plus a provable connected
server address (see that module and
``tests/test_b09b_postgres_guard.py`` for the rules and
the negative proofs). The schema name is unique per run
(``b09b_migration_test_<pid>_<uuid4>``) and cleanup drops
ONLY the exact schema this run created.

Run with PowerShell::

    $env:APP_ENV="test"
    $env:B09B_POSTGRES_TEST="1"
    $env:B09B_POSTGRES_TEST_HOST="127.0.0.1"
    $env:B09B_POSTGRES_TEST_DATABASE="viralinmas_b09b_test"
    $env:B09B_POSTGRES_TEST_USER="viralinmas_b09b"
    $env:B09B_POSTGRES_TEST_PORT="55439"
    .\\.venv\\Scripts\\python.exe -m pytest `
        tests/test_broadcast_b09b_migration_postgres.py -v
"""

import os

import pytest

APP_ENV = os.getenv("APP_ENV", "")
B09B_PG = os.getenv(
    "B09B_POSTGRES_TEST", ""
)
# Destructive: this module creates and drops schemas on a
# LOCAL test database, and it is only meaningful against a
# real PostgreSQL server. It runs in the B09B PostgreSQL
# rehearsal command together with the other B09B
# PostgreSQL modules, and is skipped in the default
# backend suite.
B09B_MIGRATION_PG = os.getenv(
    "B09B_MIGRATION_PG_TEST", ""
)

if (
    APP_ENV != "test"
    or B09B_PG != "1"
    or B09B_MIGRATION_PG != "1"
):
    pytest.skip(
        "B09B migration rehearsal requires "
        "APP_ENV=test AND B09B_POSTGRES_TEST=1 AND "
        "B09B_MIGRATION_PG_TEST=1 (destructive: it "
        "creates/drops schemas)",
        allow_module_level=True,
    )

pytestmark = pytest.mark.b09b_migration_rehearsal

from pathlib import Path  # noqa: E402

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from sqlalchemy import (  # noqa: E402
    create_engine,
    text,
)

from b09b_postgres_guard import (  # noqa: E402
    SUPPLIED_CONNECTION_ATTRIBUTE,
    SchemaOwnership,
    UnsafeMigrationSearchPathError,
    assert_safe_local_test_database,
    assert_url_has_no_search_path_options,
    build_migration_connection_url,
    check_migration_search_path,
    close_supplied_connection,
    connection_identity,
    external_migration_connection,
    read_effective_search_path,
    render_identity_report,
    verify_same_connection,
)
from app.core.config import settings  # noqa: E402

BACKEND_DIR = Path(__file__).resolve().parent.parent


def _migration_head() -> str:
    """Resolve the expected Alembic head from migration metadata.

    The rehearsal upgrades to ``head``. Deriving the expected revision
    from the migration scripts (instead of hardcoding it) keeps this
    guard correct as later milestones append revisions to the chain -
    the same pattern used by the B12 roundtrip guard.
    """
    from alembic.script import ScriptDirectory

    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option(
        "script_location", str(BACKEND_DIR / "migrations")
    )
    head = ScriptDirectory.from_config(cfg).get_heads()[0]
    assert head, (
        "Alembic migration metadata exposes no head revision."
    )
    return head


HEAD_REVISION = _migration_head()

# Attribute ``migrations/env.py`` uses to record the
# caller-supplied connection it consumed. Must match
# ``migrations/env.py``.
CONSUMED_CONNECTIONS_ATTRIBUTE = (
    "b09b_consumed_connections"
)

# The revision the B09B migration introduces
# (``b04f1a2c3d4e -> a1b2c3d4e5f6``). This is the upper end
# of the migration pair this rehearsal exercises, so it is a
# fixed historical value - it is NOT "head".
B09B_REVISION = "a1b2c3d4e5f6"

# The revision immediately below the B09B pair: the
# downgrade target whose guard this rehearsal proves.
PREVIOUS_REVISION = "b04f1a2c3d4e"

# Tables introduced by the revisions that sit ABOVE the B09B
# pair (Phase 2A operations, Phase 2B backup, Monitor Bot
# deliveries). A refused B09B downgrade has already committed
# those revisions' downgrades, so these tables must be gone
# afterwards.
NEWER_REVISION_TABLES = (
    "monitor_alert_deliveries",
    "backup_records",
    "health_components",
    "operational_alerts",
    "operational_incidents",
)

SCHEMA_PREFIX = "b09b_migration_test"

# PostgreSQL ``application_name`` used by the single
# rehearsal connection, so pg_stat_activity can be queried
# for leaks caused by the rehearsal itself.
REHEARSAL_APP_NAME = "b09b-migration-rehearsal"


# =====================================================
# SAFETY GUARD - RUNS BEFORE ANY DDL
# =====================================================

IDENTITY = assert_safe_local_test_database(
    schema_prefix=SCHEMA_PREFIX
)

print("\n" + render_identity_report(IDENTITY))

OWNERSHIP = SchemaOwnership(
    IDENTITY,
    prefix=SCHEMA_PREFIX,
)


def _admin_engine():
    return create_engine(
        IDENTITY.database_url,
        connect_args={"connect_timeout": 10},
    )


def _scoped_engine():
    return create_engine(
        IDENTITY.database_url,
        connect_args={
            "connect_timeout": 10,
            "options": (
                "-csearch_path="
                f"{OWNERSHIP.name}"
            ),
        },
    )


def _expected_env_url() -> str:
    """The URL the rehearsal MUST use.

    ``settings.database_url`` is what env.py would fall back
    to when no external connection is supplied. The
    rehearsal refuses to run if that differs from the
    verified local test URL, because then the migration
    could not be confined to the disposable schema.
    """
    return settings.database_url


def _make_supplied_alembic_config(
    *,
    safe_url: str,
) -> Config:
    """Config that hands Alembic the external connection.

    ``safe_url`` is the URL returned by
    ``build_migration_connection_url()``: it already pins
    ``search_path`` to the owned schema through a
    connection option that overrides PGOPTIONS. The
    connection the harness actually passes in is built from
    it (see ``external_migration_connection``), and
    ``config.attributes["connection"]`` is applied in
    ``_migrate``.

    ``config.attributes`` also carries the rehearsal-only
    migration context overrides, which ``env.py`` reads
    OPTIONALLY (production callers never set them):

    * ``transaction_per_migration=True`` - a failed step
      rolls back on its own so earlier steps and the
      connection survive;
    * ``transactional_ddl=False`` - a failed step does not
      leave the connection in an aborted transaction.

    Without those two, a REFUSED downgrade would leave the
    connection poisoned (SQLSTATE 25P02), which is exactly
    the "cleanup after upgrade/downgrade failure" case this
    rehearsal must prove works.
    """
    config = Config(
        str(BACKEND_DIR / "alembic.ini")
    )
    config.set_main_option(
        "script_location",
        str(BACKEND_DIR / "migrations"),
    )
    # Deliberately the same safe URL, so env.py's fallback
    # (were it ever reached) could not touch public either.
    config.set_main_option(
        "sqlalchemy.url",
        safe_url.replace("%", "%%"),
    )

    config.attributes[
        "transactional_ddl"
    ] = False
    config.attributes[
        "transaction_per_migration"
    ] = True

    return config


def _consumed_connections(config) -> list:
    """Connections env.py recorded as running the DDL.

    ``migrations/env.py`` appends each caller-supplied
    connection it consumes to ``config.attributes`` under
    ``CONSUMED_CONNECTIONS_ATTRIBUTE``. The record lives on
    the Config the harness owns, so it survives the
    throwaway env.py module.
    """
    return config.attributes.get(
        CONSUMED_CONNECTIONS_ATTRIBUTE,
        [],
    )


def _migrate(
    operation: str,
    revision: str,
    *,
    database_url: str | None = None,
) -> None:
    """Run one Alembic step on ONE verified connection.

    ``operation`` is ``"upgrade"`` or ``"downgrade"``.

    Fail-closed order:

    1. the raw URL is inspected and any
       options/search_path parameter is rejected BEFORE any
       DDL;
    2. the URL is pinned to the owned schema by
       ``build_migration_connection_url()``;
    3. a single connection is opened from that pinned URL,
       its session search_path is set explicitly, and the
       effective schema is verified on it;
    4. env.py must resolve its fallback URL to the same
       verified URL, otherwise the migration is refused;
    5. THAT connection object is put into
       ``config.attributes["connection"]`` and Alembic runs
       on it;
    6. identity before/after is compared, env.py's
       consumption is proven, and the caller's ownership of
       the connection is proven (not closed, not replaced).
    """
    raw_url = (
        database_url
        if database_url is not None
        else IDENTITY.database_url
    )

    # ---- 1. URL inspection, no DDL ----
    assert_url_has_no_search_path_options(raw_url)

    # ---- 2. Pin the owned schema into the URL ----
    safe_url = build_migration_connection_url(
        raw_url,
        owned_schema=OWNERSHIP.name,
    )

    # ---- 4. env.py fallback must resolve to the same
    #         verified URL ----
    env_url = _expected_env_url()

    if env_url != raw_url:
        raise UnsafeMigrationSearchPathError(
            "env.py fallback URL (settings.database_url) "
            "berbeda dari URL test yang diverifikasi; "
            "migrasi rehearsal tidak dapat dipastikan "
            "berada di schema milik run ini. Ditolak."
        )

    # ---- 3. ONE connection, pinned + verified ----
    with external_migration_connection(
        safe_url,
        owned_schema=OWNERSHIP.name,
        application_name=REHEARSAL_APP_NAME,
        screened_url=raw_url,
    ) as (connection, verified_identity):
        config = _make_supplied_alembic_config(
            safe_url=safe_url
        )

        # The EXACT object Alembic must use.
        config.attributes[
            SUPPLIED_CONNECTION_ATTRIBUTE
        ] = connection

        try:
            getattr(command, operation)(
                config,
                revision,
            )

        finally:
            # ---- 5/6. Identity AFTER the migration ----
            observed_identity = connection_identity(
                connection,
                owned_schema=OWNERSHIP.name,
            )

            # What env.py recorded as the consumed
            # connection, plus the observed object. Both
            # must be the verified object.
            consumed = _consumed_connections(config)

            proof = verify_same_connection(
                verified_identity,
                observed_identity,
                supplied_by_caller=True,
                env_registry=consumed,
                ddl_connection=(
                    consumed[-1]
                    if consumed
                    else None
                ),
            )

            # Ownership stays with the caller: env.py must
            # neither close nor replace the connection.
            close_supplied_connection(
                consumed,
                connection=connection,
            )

            _migrate.last_proof = proof

        assert (
            observed_identity.connection
            is verified_identity.connection
        )
        assert (
            observed_identity.backend_pid
            == verified_identity.backend_pid
        )


def _alembic_upgrade(revision="head"):
    _migrate("upgrade", revision)


def _alembic_downgrade(revision):
    _migrate("downgrade", revision)


def _current_revision() -> str | None:
    """Revisi Alembic pada schema milik run ini.

    Mengembalikan ``None`` bila tabel ``alembic_version``
    belum ada (schema masih bersih), supaya test tidak
    bergantung pada urutan eksekusi.
    """
    engine = _scoped_engine()

    try:
        with engine.connect() as conn:
            exists = conn.execute(
                text(
                    "SELECT to_regclass("
                    "'alembic_version') "
                    "IS NOT NULL"
                )
            ).scalar()

            if not exists:
                return None

            head = conn.execute(
                text(
                    "SELECT version_num "
                    "FROM alembic_version"
                )
            ).scalar()

        return head

    finally:
        engine.dispose()


def _column_exists() -> bool:
    engine = _scoped_engine()

    try:
        with engine.connect() as conn:
            return bool(
                conn.execute(
                    text(
                        "SELECT 1 FROM "
                        "information_schema.columns "
                        "WHERE table_schema = "
                        ":schema "
                        "AND table_name = "
                        "'broadcast_jobs' "
                        "AND column_name = "
                        "'audience_package_id'"
                    ),
                    {"schema": OWNERSHIP.name},
                ).scalar()
            )

    finally:
        engine.dispose()


def _constraint_exists(name: str) -> bool:
    engine = _scoped_engine()

    try:
        with engine.connect() as conn:
            return bool(
                conn.execute(
                    text(
                        "SELECT 1 FROM "
                        "pg_constraint c "
                        "JOIN pg_class t "
                        "ON t.oid = "
                        "c.conrelid "
                        "JOIN pg_namespace n "
                        "ON n.oid = t.relnamespace "
                        "WHERE c.conname = "
                        ":name "
                        "AND n.nspname = "
                        ":schema"
                    ),
                    {
                        "name": name,
                        "schema": OWNERSHIP.name,
                    },
                ).scalar()
            )

    finally:
        engine.dispose()


def _insert_job(
    *,
    key: str,
    audience: str,
    package_id: int | None,
):
    """Insert lewat jalur minimal yang valid."""
    engine = _scoped_engine()

    try:
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO broadcast_jobs ("
                    "idempotency_key, template_id, "
                    "audience, audience_package_id, "
                    "status, template_name, "
                    "media_type, caption, "
                    "target_count, sent_count, "
                    "failed_count, skipped_count, "
                    "created_by, reason"
                    ") VALUES ("
                    ":key, :template_id, "
                    ":audience, :package_id, "
                    "'planned', 'B09B', 'text', "
                    "'body', 0, 0, 0, 0, 1, "
                    "'migration rehearsal'"
                    ")"
                ),
                {
                    "key": key,
                    "template_id": 1,
                    "audience": audience,
                    "package_id": package_id,
                },
            )

    finally:
        engine.dispose()


def _count_jobs() -> int:
    engine = _scoped_engine()

    try:
        with engine.connect() as conn:
            return int(
                conn.execute(
                    text(
                        "SELECT count(*) "
                        "FROM broadcast_jobs"
                    )
                ).scalar()
                or 0
            )

    finally:
        engine.dispose()


def _delete_test_jobs():
    engine = _scoped_engine()

    try:
        with engine.begin() as conn:
            conn.execute(
                text(
                    "DELETE FROM broadcast_jobs "
                    "WHERE audience IN "
                    "('pending', 'package')"
                )
            )

    finally:
        engine.dispose()


def _delete_all_jobs():
    engine = _scoped_engine()

    try:
        with engine.begin() as conn:
            conn.execute(
                text(
                    "DELETE FROM broadcast_jobs"
                )
            )

    finally:
        engine.dispose()


def _public_table_count() -> int:
    """Jumlah tabel di schema ``public``.

    Dipakai untuk membuktikan Alembic tidak pernah
    membuat tabel di public.
    """
    engine = _admin_engine()

    try:
        with engine.connect() as conn:
            count = conn.execute(
                text(
                    "SELECT count(*) "
                    "FROM information_schema.tables "
                    "WHERE table_schema = 'public'"
                )
            ).scalar()

        return int(count or 0)

    finally:
        engine.dispose()


def _public_has_no_tables() -> bool:
    """True when the ``public`` schema holds no tables
    owned by the rehearsal."""
    return _public_table_count() == 0


def _table_exists(name: str) -> bool:
    """True when ``name`` exists in the run's owned schema."""
    engine = _scoped_engine()

    try:
        with engine.connect() as conn:
            return bool(
                conn.execute(
                    text(
                        "SELECT to_regclass(:qualified) "
                        "IS NOT NULL"
                    ),
                    {"qualified": f"{OWNERSHIP.name}.{name}"},
                ).scalar()
            )

    finally:
        engine.dispose()


def _assert_newer_revision_tables_dropped() -> None:
    """Prove the revisions ABOVE the B09B pair downgraded.

    A refused B09B downgrade is only reached after the newer
    revisions have committed their own downgrades, so their
    tables must be absent. Asserting this keeps the rehearsal
    honest about what a cross-revision downgrade really does.
    """
    for table in NEWER_REVISION_TABLES:
        assert _table_exists(table) is False, (
            f"{table} masih ada setelah downgrade lintas "
            f"revisi ditolak; rehearsal tidak mengamati "
            f"perilaku yang diharapkan."
        )


def _rehearsal_backends_idle_in_transaction() -> int:
    """Rehearsal backends left ``idle in transaction``.

    Queried through an INDEPENDENT admin connection, so it
    observes the server, not the rehearsal process.
    """
    engine = _admin_engine()

    try:
        with engine.connect() as conn:
            value = conn.execute(
                text(
                    "SELECT count(*) "
                    "FROM pg_stat_activity "
                    "WHERE datname = current_database() "
                    "AND application_name = :name "
                    "AND state = 'idle in transaction'"
                ),
                {"name": REHEARSAL_APP_NAME},
            ).scalar()

        return int(value or 0)

    finally:
        engine.dispose()


def _rehearsal_backend_count() -> int:
    engine = _admin_engine()

    try:
        with engine.connect() as conn:
            value = conn.execute(
                text(
                    "SELECT count(*) "
                    "FROM pg_stat_activity "
                    "WHERE datname = current_database() "
                    "AND application_name = :name"
                ),
                {"name": REHEARSAL_APP_NAME},
            ).scalar()

        return int(value or 0)

    finally:
        engine.dispose()


@pytest.fixture(scope="module")
def alembic_env():
    """Disposable schema lifecycle for the module.

    The rehearsal no longer relies on ``PGOPTIONS``: the
    schema is pinned on the exact connection Alembic is
    handed. The fixture only owns CREATE/DROP of the
    schema belonging to this run, and it fails loudly if
    any rehearsal backend survives it.
    """
    _reset_schema()

    try:
        yield

    finally:
        _drop_schema()


def _reset_schema():
    """Create the owned schema for this run.

    ``OWNERSHIP.create()`` performs the identity
    validation first; no DDL happens before it.
    """
    name = OWNERSHIP.create()

    assert name.startswith(SCHEMA_PREFIX)

    assert OWNERSHIP.exists() is True


def _drop_schema():
    """Drop ONLY the schema owned by this run."""
    assert OWNERSHIP.drop() is True

    assert OWNERSHIP.exists() is False


class TestMigrationDowngradeGuardRehearsal:
    def test_full_rehearsal(
        self, alembic_env
    ):
        # ---- A. upgrade head works ----
        _alembic_upgrade("head")

        assert (
            _current_revision() == HEAD_REVISION
        )
        assert _column_exists() is True
        assert _constraint_exists(
            "ck_broadcast_jobs_"
            "package_id_consistency"
        )

        # ---- B. insert pending/package rows ----
        _insert_job(
            key="b09b-mig-pending-1",
            audience="pending",
            package_id=None,
        )
        _insert_job(
            key="b09b-mig-package-1",
            audience="package",
            package_id=1,
        )
        _insert_job(
            key="b09b-mig-allusers-1",
            audience="all_users",
            package_id=None,
        )

        assert _count_jobs() == 3

        # ---- C. downgrade refuses safely ----
        with pytest.raises(Exception) as exc_info:
            _alembic_downgrade(
                PREVIOUS_REVISION
            )

        message = str(
            exc_info.value
        )

        assert (
            "audience 'pending'"
            in message
            or "pending" in message
        )
        assert "package" in message

        # ---- D. the B09B step protected itself ----
        # ``transaction_per_migration`` aktif, jadi downgrade
        # revisi-revisi DI ATAS pasangan B09B sudah commit saat
        # guard menolak. Revision berhenti di revisi B09B dan
        # tabel milestone yang lebih baru sudah hilang - itu
        # perilaku nyata downgrade lintas revisi.
        assert (
            _current_revision() == B09B_REVISION
        )
        _assert_newer_revision_tables_dropped()
        # Guard B09B berjalan SEBELUM DDL-nya, jadi kolom dan
        # kedua constraint milik step ini tetap utuh.
        assert _column_exists() is True
        assert _constraint_exists(
            "ck_broadcast_jobs_audience"
        )
        assert _constraint_exists(
            "ck_broadcast_jobs_"
            "package_id_consistency"
        )

        # Data tidak boleh hilang.
        assert _count_jobs() == 3

        # Data pending/package masih ada.
        engine = _scoped_engine()
        try:
            with engine.connect() as conn:
                pending_rows = conn.execute(
                    text(
                        "SELECT count(*) "
                        "FROM broadcast_jobs "
                        "WHERE audience IN "
                        "('pending', 'package')"
                    )
                ).scalar()

            assert int(pending_rows) == 2

        finally:
            engine.dispose()

        # ---- E. remove test rows ----
        _delete_test_jobs()

        assert _count_jobs() == 1

        # ---- F. downgrade succeeds ----
        _alembic_downgrade(
            PREVIOUS_REVISION
        )

        assert (
            _current_revision()
            == PREVIOUS_REVISION
        )
        assert _column_exists() is False
        assert (
            _constraint_exists(
                "ck_broadcast_jobs_"
                "package_id_consistency"
            )
            is False
        )
        assert _constraint_exists(
            "ck_broadcast_jobs_audience"
        )

        # Row lama dengan audience legacy tetap ada.
        assert _count_jobs() == 1

        # ---- G. upgrade head again ----
        _alembic_upgrade("head")

        assert (
            _current_revision() == HEAD_REVISION
        )
        assert _column_exists() is True
        assert _constraint_exists(
            "ck_broadcast_jobs_"
            "package_id_consistency"
        )

    def test_guard_allows_downgrade_without_problem_rows(
        self, alembic_env
    ):
        """Downgrade tetap mungkin ketika tidak ada
        row pending/package."""
        _alembic_upgrade("head")

        _delete_all_jobs()

        assert _count_jobs() == 0

        _alembic_downgrade(
            PREVIOUS_REVISION
        )

        assert (
            _current_revision()
            == PREVIOUS_REVISION
        )
        assert _column_exists() is False

        _alembic_upgrade("head")

        assert (
            _current_revision() == HEAD_REVISION
        )


# =====================================================
# SAME-CONNECTION IDENTITY PROOF (BLOCKER B09B #5)
# =====================================================


class TestSameConnectionIdentity:
    """The connection verified safe MUST be the connection
    that executes the migration DDL.

    Proof is by object/backend identity:

    * the exact ``Connection`` object placed in
      ``config.attributes["connection"]`` is the one
      ``id()``-compared before and after the migration;
    * its PostgreSQL backend PID
      (``pg_backend_pid()``) is identical before and
      after, so no replacement connection ran the DDL;
    * ``migrations/env.py`` records the object it
      consumed, and that recorded object IS the verified
      one.
    """

    def test_rehearsal_uses_exact_verified_connection(
        self, alembic_env
    ):
        _alembic_upgrade("head")

        proof = _migrate.last_proof

        assert proof.supplied_by_caller is True
        assert proof.consumed_by_env is True

        # Exact object identity, both directions.
        assert (
            proof.verified.object_id
            == proof.observed.object_id
        )
        assert (
            proof.verified.backend_pid
            == proof.observed.backend_pid
        )

        # env.py saw exactly one supplied connection,
        # and it was this object.
        assert proof.env_registry_size == 1
        assert proof.env_registry_object_ids == (
            proof.verified.object_id,
        )

        # Effective schema stayed the owned one.
        assert (
            proof.observed.current_schema
            == OWNERSHIP.name
        )
        assert "public" not in (
            proof.observed.search_path
        )

    def test_single_command_reuses_one_backend(
        self, alembic_env
    ):
        """Within ONE Alembic command the whole migration
        runs on ONE PostgreSQL backend: the same connection
        is verified before and observed after, and env.py
        recorded that exact object.

        Across separate commands the harness deliberately
        opens a fresh verified connection per step (each
        ``_migrate`` call), so backend PIDs are expected to
        differ BETWEEN commands; what must never differ is
        the verified-vs-observed identity WITHIN a command.
        """
        _alembic_upgrade("head")

        proof = _migrate.last_proof

        assert (
            proof.verified.backend_pid
            == proof.observed.backend_pid
        )
        assert (
            proof.verified.connection
            is proof.observed.connection
        )
        assert proof.consumed_by_env is True
        assert proof.env_registry_size == 1
        assert proof.env_registry_object_ids == (
            proof.verified.object_id,
        )

        _delete_all_jobs()

        _alembic_downgrade(PREVIOUS_REVISION)

        proof = _migrate.last_proof

        assert (
            proof.verified.backend_pid
            == proof.observed.backend_pid
        )
        assert (
            proof.verified.connection
            is proof.observed.connection
        )
        assert proof.consumed_by_env is True

    def test_downgrade_refusal_keeps_same_connection(
        self, alembic_env
    ):
        """Even the refused downgrade runs entirely on the
        verified connection; the guard aborts INSIDE the
        transaction, so nothing is mutated and the caller
        connection survives."""
        _alembic_upgrade("head")

        _insert_job(
            key="b09b-mig-sameconn-1",
            audience="pending",
            package_id=None,
        )

        with pytest.raises(Exception):
            _alembic_downgrade(
                PREVIOUS_REVISION
            )

        proof = _migrate.last_proof

        assert proof.consumed_by_env is True
        assert (
            proof.verified.object_id
            == proof.observed.object_id
        )
        assert (
            proof.verified.backend_pid
            == proof.observed.backend_pid
        )

        # The refused downgrade stops at the B09B revision: the
        # revisions above it already committed their downgrades,
        # while the B09B step's own guard preserved its schema.
        assert (
            _current_revision() == B09B_REVISION
        )
        _assert_newer_revision_tables_dropped()
        assert _column_exists() is True

        _delete_all_jobs()

    def test_caller_retains_connection_ownership(
        self, alembic_env
    ):
        """env.py must NOT close the supplied connection.

        The harness keeps using the very same object after
        Alembic returns: a follow-up statement on it must
        still work, and the PostgreSQL backend PID must be
        unchanged, which proves the connection was neither
        closed nor replaced.
        """
        raw_url = IDENTITY.database_url

        assert_url_has_no_search_path_options(
            raw_url
        )

        safe_url = build_migration_connection_url(
            raw_url,
            owned_schema=OWNERSHIP.name,
        )

        with external_migration_connection(
            safe_url,
            owned_schema=OWNERSHIP.name,
            screened_url=raw_url,
        ) as (connection, verified):
            config = _make_supplied_alembic_config(
                safe_url=safe_url
            )

            config.attributes[
                SUPPLIED_CONNECTION_ATTRIBUTE
            ] = connection

            command.upgrade(config, "head")

            # Alembic returned. If env.py had closed the
            # connection this would raise.
            assert not connection.closed

            after = connection_identity(
                connection,
                owned_schema=OWNERSHIP.name,
            )

            assert after.connection is verified.connection
            assert (
                after.backend_pid
                == verified.backend_pid
            )

            # AND the caller can still use it.
            alive = connection.execute(
                text("SELECT 1")
            ).scalar()

            assert alive == 1

            # env.py recorded exactly the verified object
            # as the connection it ran the DDL on.
            consumed = _consumed_connections(config)

            assert len(consumed) == 1
            assert consumed[0] is verified.connection

        # After the context manager the caller-owned
        # connection IS closed: cleanup is the caller's
        # responsibility, and it happened.
        assert connection.closed is True

    def test_no_orphan_or_idle_in_transaction_backend(
        self, alembic_env
    ):
        """No rehearsal backend is left running, and none is
        left ``idle in transaction``.

        The rehearsal temporarily names its connection so
        pg_stat_activity can be queried for it.
        """
        # Use the named application so the check is
        # meaningful.
        engine = create_engine(
            IDENTITY.database_url,
            connect_args={
                "connect_timeout": 10,
                "options": (
                    "-capplication_name="
                    f"{REHEARSAL_APP_NAME}"
                ),
            },
            poolclass=None,
        )

        try:
            with engine.connect() as conn:
                # Read-only check on the live connection,
                # then leave cleanly.
                assert (
                    conn.execute(
                        text("SELECT 1")
                    ).scalar()
                    == 1
                )

        finally:
            engine.dispose()

        # Independent observer: nothing in this state.
        assert (
            _rehearsal_backends_idle_in_transaction()
            == 0
        )

        # And no rehearsal-tagged backend lingers.
        assert _rehearsal_backend_count() == 0


# =====================================================
# FAIL-CLOSED SEARCH_PATH REHEARSAL (BLOCKER B09B #4)
# =====================================================


def _run_alembic_with_url(
    database_url: str,
    revision: str = "head",
) -> None:
    """Jalankan Alembic upgrade lewat GATE fail-closed.

    URL berbahaya ditolak SEBELUM Alembic dipanggil
    (sebelum koneksi dibuka), sehingga tidak ada DDL yang
    dapat menyentuh public.
    """
    _migrate(
        "upgrade",
        revision,
        database_url=database_url,
    )


class TestMigrationSearchPathFailClosed:
    """URL connection options TIDAK boleh membelokkan
    Alembic ke luar schema milik run ini."""

    def test_url_with_options_search_path_public_rejected(
        self, alembic_env
    ):
        """URL ?options=-csearch_path%3Dpublic ditolak
        SEBELUM DDL: tidak ada CREATE/ALTER/DROP
        terhadap public."""
        url = (
            IDENTITY.database_url
            + "?options=-csearch_path%3Dpublic"
        )

        before_revision = _current_revision()
        before_public_tables = (
            _public_table_count()
        )

        with pytest.raises(
            UnsafeMigrationSearchPathError
        ) as exc_info:
            _run_alembic_with_url(url)

        assert (
            "search_path"
            in str(exc_info.value).lower()
        )

        # Tidak ada DDL: revision dan public tidak
        # berubah.
        assert (
            _current_revision()
            == before_revision
        )
        assert (
            _public_table_count()
            == before_public_tables
        )

    def test_url_with_conflicting_search_path_rejected(
        self, alembic_env
    ):
        other = (
            f"{SCHEMA_PREFIX}_9999_"
            + "0" * 32
        )

        for query in (
            f"?options=-csearch_path%3D{other}",
            f"?search_path={other}",
            "?options=-c%20search_path%3D"
            "public",
        ):
            url = IDENTITY.database_url + query

            before_revision = _current_revision()

            with pytest.raises(
                UnsafeMigrationSearchPathError
            ):
                _run_alembic_with_url(url)

            assert (
                _current_revision()
                == before_revision
            )

    def test_no_ddl_against_public_before_rejection(
        self, alembic_env
    ):
        """Bukti eksplisit: public tetap tanpa tabel
        setelah URL berbahaya ditolak, dan DDL Alembic
        tidak pernah dipanggil."""
        assert _public_has_no_tables() is True

        url = (
            IDENTITY.database_url
            + "?options=-csearch_path%3Dpublic"
        )

        with pytest.raises(
            UnsafeMigrationSearchPathError
        ):
            _run_alembic_with_url(url)

        assert _public_has_no_tables() is True

    def test_build_migration_url_pins_owned_schema(
        self, alembic_env
    ):
        """URL yang benar-benar dipakai harness selalu
        memuat schema milik run ini."""
        pinned = build_migration_connection_url(
            IDENTITY.database_url,
            owned_schema=OWNERSHIP.name,
        )

        assert "options=" in pinned
        assert (
            OWNERSHIP.name in pinned
        )
        assert "public" not in pinned

    def test_safe_url_effective_schema_is_owned(
        self, alembic_env
    ):
        """URL aman: schema efektif = schema milik run."""
        engine = _scoped_engine()

        try:
            with engine.connect() as conn:
                (
                    search_path,
                    current_schema,
                ) = read_effective_search_path(conn)

        finally:
            engine.dispose()

        check_migration_search_path(
            IDENTITY.database_url,
            owned_schema=OWNERSHIP.name,
            effective_search_path=search_path,
            effective_current_schema=(
                current_schema
            ),
        )

        assert current_schema == OWNERSHIP.name
        assert "public" not in search_path

    def test_effective_schema_mismatch_fails_closed(
        self,
    ):
        """check_migration_search_path menolak schema
        efektif yang bukan milik run ini."""
        with pytest.raises(Exception):
            check_migration_search_path(
                IDENTITY.database_url,
                owned_schema=OWNERSHIP.name,
                effective_search_path="public",
                effective_current_schema=(
                    "public"
                ),
            )

        with pytest.raises(Exception):
            check_migration_search_path(
                IDENTITY.database_url,
                owned_schema=OWNERSHIP.name,
                effective_search_path=(
                    f"{OWNERSHIP.name}, public"
                ),
                effective_current_schema=(
                    OWNERSHIP.name
                ),
            )

    def test_build_migration_url_is_materially_used(
        self, alembic_env
    ):
        """``build_migration_connection_url`` bukan dekorasi.

        The exact URL it returns is the one the rehearsal
        opens the migration connection from: the effective
        search_path of that connection must therefore
        contain the owned schema.
        """
        pinned = build_migration_connection_url(
            IDENTITY.database_url,
            owned_schema=OWNERSHIP.name,
        )

        with external_migration_connection(
            pinned,
            owned_schema=OWNERSHIP.name,
            screened_url=IDENTITY.database_url,
        ) as (connection, identity):
            assert (
                identity.current_schema
                == OWNERSHIP.name
            )
            assert "public" not in identity.search_path

            # The connection built from the pinned URL is
            # live and usable; the caller owns it.
            assert connection.closed is False
            assert (
                connection.execute(
                    text("SELECT 1")
                ).scalar()
                == 1
            )

    def test_public_remains_untouched_after_rehearsal(
        self, alembic_env
    ):
        """Setelah seluruh rehearsal, public tetap
        bersih dan schema milik run dapat
        di-upgrade/downgrade ulang."""
        assert _public_has_no_tables() is True

        _alembic_upgrade("head")
        assert _current_revision() == HEAD_REVISION

        _delete_all_jobs()

        _alembic_downgrade(
            PREVIOUS_REVISION
        )
        assert (
            _current_revision()
            == PREVIOUS_REVISION
        )

        _alembic_upgrade("head")
        assert _current_revision() == HEAD_REVISION

        assert _public_has_no_tables() is True
