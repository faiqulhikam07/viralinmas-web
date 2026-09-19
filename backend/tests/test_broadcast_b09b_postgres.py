"""B09B real PostgreSQL verification.

These are the ONLY B09B concurrency, DB constraint, and
persistence proofs. Everything here uses real PostgreSQL
sessions; nothing is faked.

Safety model
------------
This module performs DESTRUCTIVE schema DDL. Before any
DDL::

    b09b_postgres_guard.assert_safe_local_test_database()

Stage 1 (no connection is opened) verifies APP_ENV, the
B09B_POSTGRES_TEST marker, the ``postgresql+psycopg``
driver, and that the explicitly declared expected
host/database/user/port match DATABASE_URL exactly after
normalization. The expected host must be loopback, and
``B09B_POSTGRES_TEST_HOST`` is MANDATORY: ``localhost``
and ``127.0.0.1`` are not folded together, so the
operator has to state the host DATABASE_URL really uses.
Known production database names are rejected.

Stage 2 then proves the CONNECTED server identity by
asking the server itself over TWO INDEPENDENT
CONNECTIONS, each using a distinct
``application_name``. Both connections must report an
identical tuple of ``current_database()``,
``current_user``, ``inet_server_addr()``,
``inet_server_port()``, ``current_setting('port')``,
``pg_postmaster_start_time()`` and the database owner.

Locality is proven by ``inet_server_addr()``, which is
the address this connection actually landed on. It must
be a loopback address, and it must match the declared
expected host (an IP literal pins that exact address;
``localhost`` allows either loopback address because the
resolver may pick IPv4 or IPv6). A NULL
``inet_server_addr()`` (Unix-domain socket, or any case
where the address cannot be read) is REJECTED: B09B
requires TCP loopback and fails closed when the
connected address cannot be proven.

Documented container exception: a server reporting the
default port 5432 while the client connects through a
mapped host port cannot prove the host port, so only
that specific shape is tolerated. The DATABASE_URL port,
the connected address, the database, the user and the
database owner must always match.

The negative proofs for all of the above (including the
proof that no ``CREATE SCHEMA`` runs when the guard
fails) live in ``tests/test_b09b_postgres_guard.py`` and
need no PostgreSQL server.

Schema isolation
----------------
The schema name is unique per test run
(``b09b_test_<pid>_<uuid4>``). Cleanup drops ONLY the
exact schema created by this run, and only if it still
matches this run's ownership pattern.

Run with PowerShell::

    $env:APP_ENV="test"
    $env:B09B_POSTGRES_TEST="1"
    $env:B09B_POSTGRES_TEST_HOST="127.0.0.1"
    $env:B09B_POSTGRES_TEST_DATABASE="viralinmas_b09b_test"
    $env:B09B_POSTGRES_TEST_USER="viralinmas_b09b"
    $env:B09B_POSTGRES_TEST_PORT="55439"
    .\\.venv\\Scripts\\python.exe -m pytest `
        tests/test_broadcast_b09b_postgres.py -v

Coverage
--------
A. deterministic blocking unique race, same payload
   -> loser BLOCKED on the unique index, then
   compatible replay
B. deterministic blocking unique race, different
   payload -> idempotency conflict
C. loser session remains usable; pre-existing flushed
   work in the loser outer transaction survives
D. SQLSTATE 23505 + uq_broadcast_jobs_idempotency_key
   classification; other IntegrityError is re-raised
E. DB CHECK constraints for audience/package pairing
F. pending audience derived from transactions only
G. blocklist final state persists across commit/reload
"""

import os

import pytest

APP_ENV = os.getenv("APP_ENV", "")
B09B_PG = os.getenv(
    "B09B_POSTGRES_TEST", ""
)

if APP_ENV != "test" or B09B_PG != "1":
    pytest.skip(
        "B09B PostgreSQL tests require "
        "APP_ENV=test AND B09B_POSTGRES_TEST=1",
        allow_module_level=True,
    )

import time  # noqa: E402
from datetime import (  # noqa: E402
    datetime,
    timezone,
)
from threading import (  # noqa: E402
    Event,
    Thread,
)

from sqlalchemy import (  # noqa: E402
    create_engine,
    func,
    select,
    text,
)
from sqlalchemy.exc import (  # noqa: E402
    IntegrityError,
)
from sqlalchemy.orm import Session  # noqa: E402

from b09b_postgres_guard import (  # noqa: E402
    SchemaOwnership,
    assert_safe_local_test_database,
    render_identity_report,
)
from app.models import (  # noqa: E402
    AdminRole,
    AdminUser,
    AuditLog,
    BotBlocklist,
    BroadcastJob,
    BroadcastJobRecipient,
    BroadcastMediaType,
    BroadcastTemplate,
    PaymentBotAdmin,
    PaymentTransaction,
    PaymentUser,
    VipEntitlement,
    VipPackage,
)
from app.schemas.broadcast_jobs import (  # noqa: E402
    BroadcastJobPlanRequest,
)
from app.services.broadcast_jobs_service import (  # noqa: E402
    _is_idempotency_unique_violation,
    BroadcastIdempotencyConflictError,
    BroadcastJobInvalidStateError,
    IDEMPOTENCY_UNIQUE_CONSTRAINT,
    UNIQUE_VIOLATION_SQLSTATE,
    cancel_broadcast_job,
    create_broadcast_job,
    resolve_recipient_ids,
)
from app.services.broadcast_worker_service import (  # noqa: E402
    claim_next_broadcast_recipient,
    process_broadcast_recipient,
    refresh_broadcast_job_counters,
)
from app.services import (  # noqa: E402
    broadcast_worker_service as _worker_module,
)
from app.services.telegram_api_client import (  # noqa: E402
    TelegramApiError,
)

# =====================================================
# SAFETY GUARD - RUNS BEFORE ANY DDL
# =====================================================

IDENTITY = assert_safe_local_test_database()

print("\n" + render_identity_report(IDENTITY))

OWNERSHIP = SchemaOwnership(IDENTITY)

WINNER_APP_NAME = "b09b-winner"
LOSER_APP_NAME = "b09b-loser"

# Semua wait di file ini WAJIB bounded. Tidak ada
# loop tanpa deadline, dan tidak ada sleep yang
# dipakai sebagai bukti.
OBSERVE_TIMEOUT_SECONDS = 15.0
POLL_INTERVAL_SECONDS = 0.02
THREAD_READY_TIMEOUT_SECONDS = 20.0
THREAD_JOIN_TIMEOUT_SECONDS = 30.0

# Loser tidak boleh menunggu lock selamanya kalau
# winner gagal dilepaskan karena bug di test.
LOSER_LOCK_TIMEOUT_MS = 30000

# TRUNCATE fixture juga fail-fast supaya transaction
# bocor terlihat sebagai error, bukan hang.
TRUNCATE_LOCK_TIMEOUT_MS = 10000


OWNER_ID = 9901
TEMPLATE_ID = 9902
PACKAGE_A = 9903
PACKAGE_B = 9904


TABLES = [
    AdminUser.__table__,
    AuditLog.__table__,
    PaymentUser.__table__,
    VipPackage.__table__,
    VipEntitlement.__table__,
    PaymentTransaction.__table__,
    BotBlocklist.__table__,
    PaymentBotAdmin.__table__,
    BroadcastTemplate.__table__,
    BroadcastJob.__table__,
    BroadcastJobRecipient.__table__,
]


def _make_engine():
    """Engine yang search_path-nya dipaksa ke schema
    disposable milik run ini."""
    return create_engine(
        IDENTITY.database_url,
        connect_args={
            "connect_timeout": 10,
            "options": (
                "-csearch_path="
                f"{OWNERSHIP.name}"
            ),
        },
        poolclass=None,
    )


def _admin_engine():
    return create_engine(
        IDENTITY.database_url,
        connect_args={
            "connect_timeout": 10,
        },
    )


@pytest.fixture(scope="module")
def schema_engine():
    # Guard sudah lulus sebelum baris ini; tidak ada
    # DDL yang dijalankan di luar schema milik run ini.
    OWNERSHIP.create()

    engine = _make_engine()

    for table in TABLES:
        table.create(
            engine,
            checkfirst=True,
        )

    try:
        yield engine
    finally:
        engine.dispose()

        # Hanya schema milik run ini yang di-drop.
        assert OWNERSHIP.drop() is True

        assert OWNERSHIP.exists() is False


def _truncate(engine):
    names = ", ".join(
        f"{OWNERSHIP.name}.{table.name}"
        for table in TABLES
    )

    with engine.connect().execution_options(
        isolation_level="AUTOCOMMIT"
    ) as conn:
        # Backstop: kalau ada transaction bocor dari
        # test sebelumnya, TRUNCATE harus GAGAL cepat
        # dengan error jelas, bukan menggantung
        # selamanya menunggu ACCESS EXCLUSIVE.
        conn.execute(
            text(
                "SET lock_timeout = "
                f"'{TRUNCATE_LOCK_TIMEOUT_MS}ms'"
            )
        )
        conn.execute(
            text(
                f"TRUNCATE {names} "
                "RESTART IDENTITY CASCADE"
            )
        )


@pytest.fixture
def pg(schema_engine):
    _truncate(schema_engine)

    session = Session(
        schema_engine,
        expire_on_commit=False,
    )

    session.add(
        AdminUser(
            id=OWNER_ID,
            username="b09b-pg-owner",
            password_hash=(
                "local-test-only"
            ),
            role=AdminRole.OWNER,
            is_active=True,
        )
    )
    session.add(
        BroadcastTemplate(
            id=TEMPLATE_ID,
            name="B09B PG Template",
            media_type=(
                BroadcastMediaType.TEXT
            ),
            caption="pg caption",
        )
    )
    session.add_all(
        [
            VipPackage(
                id=PACKAGE_A,
                nama="PG VIP A",
                harga=10000,
                duration_days=30,
            ),
            VipPackage(
                id=PACKAGE_B,
                nama="PG VIP B",
                harga=20000,
                duration_days=30,
            ),
        ]
    )
    session.add_all(
        [
            PaymentUser(
                user_id=uid,
                first_name=f"pg_{uid}",
            )
            for uid in (
                7001,
                7002,
                7003,
            )
        ]
    )
    session.commit()

    try:
        yield session
    finally:
        session.rollback()
        session.close()


def _payload(**overrides):
    data = dict(
        template_id=TEMPLATE_ID,
        audience="all_users",
        reason="b09b postgres reason",
        idempotency_key=(
            "b09b-pg-key-12345678"
        ),
        confirmation="PLAN",
    )
    data.update(overrides)
    return BroadcastJobPlanRequest(**data)


def _job_count(session):
    return int(
        session.scalar(
            select(
                func.count()
            ).select_from(BroadcastJob)
        )
        or 0
    )


def make_broadcast_job(key):
    """Row broadcast job minimal yang valid,
    dipakai untuk memicu unique violation nyata."""
    return BroadcastJob(
        idempotency_key=key,
        template_id=TEMPLATE_ID,
        audience="all_users",
        status="planned",
        template_name="B09B probe",
        media_type="text",
        caption="probe",
        target_count=0,
        sent_count=0,
        failed_count=0,
        skipped_count=0,
        created_by=OWNER_ID,
        reason="b09b probe reason",
    )


def _admin_connection(app_name):
    """Koneksi admin AUTOCOMMIT dengan
    application_name yang stabil, dipakai untuk
    menanyakan pg_stat_activity."""
    engine = create_engine(
        IDENTITY.database_url,
        connect_args={
            "connect_timeout": 10,
        },
    )

    conn = engine.connect().execution_options(
        isolation_level="AUTOCOMMIT"
    )

    conn.execute(
        text(
            "SELECT set_config("
            "'application_name', "
            ":name, false)"
        ),
        {"name": app_name},
    )

    return engine, conn


def _activity_snapshot(observer_conn):
    """Diagnostik lengkap untuk pesan kegagalan."""
    rows = observer_conn.execute(
        text(
            """
            SELECT
                pid,
                state,
                wait_event_type,
                wait_event,
                application_name,
                pg_blocking_pids(pid)::text
                    AS blocked_by,
                left(coalesce(query, ''), 120)
                    AS query
            FROM pg_stat_activity
            WHERE datname = current_database()
            ORDER BY pid
            """
        )
    ).mappings().all()

    return [dict(row) for row in rows]


def _format_activity(observer_conn):
    lines = ["pg_stat_activity snapshot:"]

    for row in _activity_snapshot(
        observer_conn
    ):
        lines.append(f"  {row}")

    return "\n".join(lines)


class BlockingNotObservedError(
    AssertionError
):
    """Loser tidak pernah terbukti terblokir.

    Dinaikkan sebagai AssertionError supaya test
    GAGAL dengan diagnostik, bukan menggantung atau
    lulus diam-diam.
    """


def _wait_until_blocked_by(
    observer_conn,
    *,
    blocked_pid,
    blocker_pid,
    timeout=OBSERVE_TIMEOUT_SECONDS,
):
    """Bukti deterministik bahwa loser TERBLOKIR oleh
    winner, dari PostgreSQL sendiri.

    Mekanisme: ``pg_blocking_pids(loser_pid)`` harus
    memuat PID winner.

    Ini mekanisme kanonik PostgreSQL untuk
    "siapa memblokir siapa". Backend yang menunggu
    duplicate key TIDAK menahan lock ungranted pada
    index; ia menunggu ``transactionid`` milik
    inserter (wait_event ``XactLockTableWait``).
    Detektor lama memakai
    ``pg_locks.granted = false AND relation =
    <index oid>``, yang karena itu tidak pernah
    cocok dan selalu timeout.

    Wait ini BOUNDED. Kalau kondisi tidak pernah
    tercapai, fungsi meng-raise
    ``BlockingNotObservedError`` dengan snapshot
    pg_stat_activity, sehingga test gagal cepat dan
    informatif, bukan hang.
    """
    deadline = time.monotonic() + timeout

    query = text(
        """
        SELECT
            a.pid,
            a.state,
            a.wait_event_type,
            a.wait_event,
            a.application_name,
            pg_blocking_pids(a.pid)
                AS blocking_pids,
            left(coalesce(a.query, ''), 200)
                AS query
        FROM pg_stat_activity a
        WHERE a.pid = :blocked_pid
        """
    )

    last = None

    while True:
        row = observer_conn.execute(
            query,
            {"blocked_pid": blocked_pid},
        ).mappings().first()

        if row is not None:
            last = dict(row)

            blocking_pids = (
                last.get("blocking_pids") or []
            )

            if blocker_pid in blocking_pids:
                # Bukti kuat: PostgreSQL sendiri
                # menyatakan loser diblokir winner.
                last["observed_via"] = (
                    "pg_blocking_pids"
                )
                last["blocker_pid"] = blocker_pid

                return last

        if time.monotonic() >= deadline:
            raise BlockingNotObservedError(
                "Loser pid "
                f"{blocked_pid} tidak pernah "
                "terbukti diblokir oleh winner "
                f"pid {blocker_pid} dalam "
                f"{timeout}s.\n"
                "Jalur unique collision TIDAK "
                "terbukti, jadi test ini tidak "
                "boleh dinyatakan lulus.\n"
                f"last observation: {last!r}\n"
                + _format_activity(observer_conn)
            )

        time.sleep(POLL_INTERVAL_SECONDS)


def _wait_for_backend_in_transaction(
    observer_conn,
    *,
    pid,
    timeout=OBSERVE_TIMEOUT_SECONDS,
):
    """Bukti winner sudah memegang transaction yang
    BELUM commit di server.

    Bounded; meng-raise diagnostik saat gagal.
    """
    deadline = time.monotonic() + timeout

    query = text(
        """
        SELECT pid, state, backend_xid::text AS xid,
               left(coalesce(query, ''), 200)
                   AS query
        FROM pg_stat_activity
        WHERE pid = :pid
        """
    )

    last = None

    while True:
        row = observer_conn.execute(
            query,
            {"pid": pid},
        ).mappings().first()

        if row is not None:
            last = dict(row)

            # backend_xid != NULL membuktikan
            # transaction menulis dan belum commit.
            if last.get("xid") is not None:
                return last

        if time.monotonic() >= deadline:
            raise BlockingNotObservedError(
                f"Winner pid {pid} tidak pernah "
                "terlihat memegang transaction "
                "yang belum commit dalam "
                f"{timeout}s.\n"
                f"last observation: {last!r}\n"
                + _format_activity(observer_conn)
            )

        time.sleep(POLL_INTERVAL_SECONDS)



# =====================================================
# A + B + C. DETERMINISTIC BLOCKING UNIQUE RACE
# =====================================================


class TestPostgresBlockingUniqueRace:
    """Race deterministik yang benar-benar menyentuh
    jalur unique violation.

    Race berbasis Barrier saja tidak cukup: di bawah
    READ COMMITTED peserta kedua sering sudah melihat
    winner pada pre-check SELECT, sehingga jalur
    IntegrityError tidak pernah dieksekusi.

    Di sini winner menahan INSERT yang BELUM commit
    pada idempotency_key yang sama. PostgreSQL akan
    memblokir INSERT loser sampai winner commit, lalu
    melepaskannya sebagai UniqueViolation.

    Bukti blocking TIDAK berbasis durasi. Test
    menunggu sampai ``pg_blocking_pids(loser_pid)``
    memuat PID winner, yaitu pernyataan PostgreSQL
    sendiri bahwa loser diblokir winner.

    Semua wait bounded, dan winner/loser selalu
    dilepaskan di ``finally`` supaya kegagalan
    observasi tidak pernah menggantungkan suite.
    """

    KEY = "b09b-blocking-key-1234"
    PRE_WORK_USER = 7600

    # -------------------------------------------------
    # helpers
    # -------------------------------------------------

    @staticmethod
    def _session_pid(session):
        return int(
            session.execute(
                text("SELECT pg_backend_pid()")
            ).scalar()
        )

    def _open_winner(
        self,
        schema_engine,
        observer_conn,
        *,
        audience="all_users",
        package_id=None,
        reason="b09b postgres reason",
    ):
        """Winner session dengan INSERT belum commit.

        Return ``(winner_session, winner_pid)``.

        Kalau apa pun gagal, session langsung ditutup
        supaya tidak ada transaction menggantung.
        """
        winner = Session(
            schema_engine,
            expire_on_commit=False,
        )

        try:
            winner.execute(
                text(
                    "SELECT set_config("
                    "'application_name', "
                    ":name, false)"
                ),
                {"name": WINNER_APP_NAME},
            )

            winner.add(
                BroadcastJob(
                    idempotency_key=self.KEY,
                    template_id=TEMPLATE_ID,
                    audience=audience,
                    audience_package_id=(
                        package_id
                    ),
                    status="planned",
                    template_name=(
                        "B09B PG Template"
                    ),
                    media_type="text",
                    caption="pg caption",
                    target_count=0,
                    sent_count=0,
                    failed_count=0,
                    skipped_count=0,
                    created_by=OWNER_ID,
                    reason=reason,
                )
            )
            winner.flush()

            winner_pid = self._session_pid(
                winner
            )

            # Bukti: winner benar-benar memegang
            # transaction menulis yang belum commit.
            _wait_for_backend_in_transaction(
                observer_conn,
                pid=winner_pid,
            )

            return winner, winner_pid

        except BaseException:
            winner.rollback()
            winner.close()
            raise

    @staticmethod
    def _release_winner(winner):
        """Selalu dipanggil di finally.

        Commit adalah jalur normal (melepas loser).
        Kalau commit gagal, transaction tetap
        dibatalkan supaya tidak ada lock tertinggal
        yang membuat test berikutnya hang.
        """
        try:
            winner.commit()

        except BaseException:
            try:
                winner.rollback()
            except BaseException:
                pass
            raise

        finally:
            winner.close()

    def _spawn_loser(
        self,
        schema_engine,
        payload,
        *,
        follow_up_key=None,
    ):
        """Jalankan loser di thread.

        Return ``(thread, outcome, ready_event,
        pid_box, finished_event)``.
        """
        outcome: dict[str, object] = {}
        pid_box: dict[str, int] = {}
        ready = Event()
        finished = Event()

        def loser_work():
            loser = Session(
                schema_engine,
                expire_on_commit=False,
            )

            try:
                loser.execute(
                    text(
                        "SELECT set_config("
                        "'application_name', "
                        ":name, false)"
                    ),
                    {"name": LOSER_APP_NAME},
                )

                # Safety net: kalau winner tidak
                # pernah dilepaskan karena bug di
                # test, loser menyerah dengan error
                # daripada menunggu selamanya.
                loser.execute(
                    text(
                        "SET lock_timeout = "
                        f"'{LOSER_LOCK_TIMEOUT_MS}"
                        "ms'"
                    )
                )

                # Pekerjaan lain yang harus bertahan
                # melewati collision (bukti
                # SAVEPOINT, bukan rollback penuh).
                loser.add(
                    PaymentUser(
                        user_id=(
                            self.PRE_WORK_USER
                        ),
                        first_name=(
                            "pre-existing-work"
                        ),
                    )
                )
                loser.flush()

                pid_box["pid"] = (
                    self._session_pid(loser)
                )

                # Baru sekarang test boleh mulai
                # mengamati: pre-work sudah flushed
                # dan PID sudah diketahui.
                ready.set()

                row, created = (
                    create_broadcast_job(
                        db=loser,
                        owner=loser.get(
                            AdminUser,
                            OWNER_ID,
                        ),
                        payload=payload,
                    )
                )

                outcome["result"] = (
                    "created"
                    if created
                    else "replayed"
                )
                outcome["job_id"] = row.id

                if follow_up_key is not None:
                    # Session harus masih bisa
                    # membaca setelah collision.
                    outcome["readable"] = (
                        _job_count(loser)
                    )

                    (
                        _,
                        follow_created,
                    ) = create_broadcast_job(
                        db=loser,
                        owner=loser.get(
                            AdminUser,
                            OWNER_ID,
                        ),
                        payload=_payload(
                            idempotency_key=(
                                follow_up_key
                            ),
                        ),
                    )

                    outcome[
                        "follow_created"
                    ] = follow_created

                loser.commit()
                outcome["committed"] = True

            except (
                BroadcastIdempotencyConflictError
            ):
                outcome["result"] = "conflict"

                try:
                    # Kontrak: session masih hidup
                    # setelah conflict.
                    loser.commit()
                    outcome["committed"] = True

                except BaseException as exc:
                    outcome["result"] = (
                        "error:"
                        f"{type(exc).__name__}"
                    )
                    outcome["detail"] = str(exc)
                    loser.rollback()

            except BaseException as exc:
                outcome["result"] = (
                    f"error:{type(exc).__name__}"
                )
                outcome["detail"] = str(exc)

                try:
                    loser.rollback()
                except BaseException:
                    pass

            finally:
                # ready selalu di-set supaya test
                # tidak menunggu event yang tidak
                # akan pernah datang.
                ready.set()
                finished.set()
                loser.close()

        thread = Thread(
            target=loser_work,
            name="b09b-loser",
            daemon=True,
        )
        thread.start()

        return (
            thread,
            outcome,
            ready,
            pid_box,
            finished,
        )

    def _race(
        self,
        schema_engine,
        payload,
        *,
        audience="all_users",
        package_id=None,
        reason="b09b postgres reason",
        follow_up_key=None,
    ):
        """Orkestrasi race lengkap, bounded dan selalu
        bersih.

        Urutan yang dibuktikan:

        A. winner INSERT idempotency key, TIDAK commit
        B. loser mencoba key yang sama
        C. test MENGAMATI loser diblokir winner lewat
           pg_blocking_pids
        D. baru setelah itu winner commit
        E. loser lanjut melewati recovery
           IntegrityError

        Return ``(outcome, blocking_evidence)``.
        """
        engine, observer = _admin_connection(
            "b09b-observer"
        )

        winner = None
        thread = None
        outcome: dict[str, object] = {}
        blocking = None

        try:
            winner, winner_pid = (
                self._open_winner(
                    schema_engine,
                    observer,
                    audience=audience,
                    package_id=package_id,
                    reason=reason,
                )
            )

            (
                thread,
                outcome,
                ready,
                pid_box,
                finished,
            ) = self._spawn_loser(
                schema_engine,
                payload,
                follow_up_key=follow_up_key,
            )

            assert ready.wait(
                timeout=(
                    THREAD_READY_TIMEOUT_SECONDS
                )
            ), (
                "Loser thread tidak pernah siap "
                f"dalam {THREAD_READY_TIMEOUT_SECONDS}"
                "s; outcome sejauh ini: "
                f"{outcome!r}"
            )

            loser_pid = pid_box.get("pid")

            assert loser_pid is not None, (
                "Loser tidak melaporkan backend "
                f"pid; outcome: {outcome!r}"
            )

            # ---- C. OBSERVE blocking (bounded) ----
            # Meng-raise BlockingNotObservedError
            # dengan diagnostik kalau tidak terbukti.
            blocking = _wait_until_blocked_by(
                observer,
                blocked_pid=loser_pid,
                blocker_pid=winner_pid,
            )

            # Loser wajib masih berjalan: kalau sudah
            # selesai, ia tidak menempuh jalur
            # collision.
            assert not finished.is_set(), (
                "Loser selesai sebelum winner "
                "commit; jalur unique collision "
                "tidak terbukti. outcome: "
                f"{outcome!r}"
            )

            outcome["blocking_evidence"] = (
                blocking
            )

        finally:
            # ---- D. winner SELALU dilepaskan ----
            if winner is not None:
                try:
                    self._release_winner(winner)
                except BaseException:
                    pass

            # ---- E. loser SELALU di-join ----
            if thread is not None:
                thread.join(
                    timeout=(
                        THREAD_JOIN_TIMEOUT_SECONDS
                    )
                )

                if thread.is_alive():
                    diagnostics = (
                        _format_activity(observer)
                    )

                    raise AssertionError(
                        "Loser thread tidak selesai "
                        "dalam "
                        f"{THREAD_JOIN_TIMEOUT_SECONDS}"
                        "s setelah winner commit.\n"
                        f"outcome: {outcome!r}\n"
                        f"{diagnostics}"
                    )

            try:
                observer.close()
            finally:
                engine.dispose()

        return outcome, blocking

    # -------------------------------------------------
    # tests
    # -------------------------------------------------

    def test_a_blocked_loser_gets_compatible_replay(
        self, pg, schema_engine
    ):
        outcome, blocking = self._race(
            schema_engine,
            _payload(
                idempotency_key=self.KEY
            ),
        )

        # Bukti eksplisit: loser memang terblokir di
        # unique key winner sebelum winner commit.
        assert blocking is not None
        assert (
            blocking["observed_via"]
            == "pg_blocking_pids"
        )
        assert (
            blocking["wait_event_type"]
            == "Lock"
        ), blocking

        assert (
            outcome.get("result")
            == "replayed"
        ), outcome
        assert (
            outcome.get("committed")
            is True
        ), outcome

        verify = Session(schema_engine)
        try:
            # Tepat satu job row.
            assert (
                _job_count(verify) == 1
            )

            # Pekerjaan lain milik loser tidak
            # boleh hilang (bukti SAVEPOINT,
            # bukan rollback penuh).
            assert (
                verify.get(
                    PaymentUser,
                    self.PRE_WORK_USER,
                )
                is not None
            ), (
                "Loser transaction kehilangan "
                "pekerjaan lain: unique "
                "collision ditangani dengan "
                "rollback seluruh transaction, "
                "bukan SAVEPOINT."
            )
        finally:
            verify.close()

    def test_b_blocked_loser_gets_idempotency_conflict(
        self, pg, schema_engine
    ):
        outcome, blocking = self._race(
            schema_engine,
            _payload(
                idempotency_key=self.KEY,
                audience="active_members",
            ),
            audience="all_users",
        )

        assert blocking is not None
        assert (
            blocking["observed_via"]
            == "pg_blocking_pids"
        )

        assert (
            outcome.get("result")
            == "conflict"
        ), outcome

        verify = Session(schema_engine)
        try:
            assert (
                _job_count(verify) == 1
            )
        finally:
            verify.close()

    def test_b_blocked_loser_conflict_on_legacy_package_job(
        self, pg, schema_engine
    ):
        """PAY-022: job legacy ber-audience `package` yang sudah memegang
        idempotency key tetap menghasilkan conflict deterministik untuk
        plan ber-kontrak baru, bukan replay/reuse yang keliru.
        """
        pg.add(
            VipEntitlement(
                user_id=7001,
                package_id=PACKAGE_B,
                status="active",
            )
        )
        pg.commit()

        outcome, blocking = self._race(
            schema_engine,
            _payload(
                idempotency_key=self.KEY,
                audience="all_users",
            ),
            audience="package",
            package_id=PACKAGE_A,
        )

        assert blocking is not None

        assert (
            outcome.get("result")
            == "conflict"
        ), outcome

        verify = Session(schema_engine)
        try:
            assert (
                _job_count(verify) == 1
            )
        finally:
            verify.close()

    def test_c_loser_session_usable_after_blocking_collision(
        self, pg, schema_engine
    ):
        """Setelah collision ditangani, session loser
        harus tetap dapat membaca, menulis job baru,
        dan commit."""
        outcome, blocking = self._race(
            schema_engine,
            _payload(
                idempotency_key=self.KEY
            ),
            follow_up_key=(
                "b09b-blocking-followup-1"
            ),
        )

        assert blocking is not None
        assert (
            blocking["observed_via"]
            == "pg_blocking_pids"
        )

        assert (
            outcome.get("result")
            == "replayed"
        ), outcome
        assert (
            outcome.get("readable") == 1
        ), outcome
        assert (
            outcome.get("follow_created")
            is True
        ), outcome
        assert (
            outcome.get("committed") is True
        ), outcome

        verify = Session(schema_engine)
        try:
            # winner + follow-up job.
            assert (
                _job_count(verify) == 2
            )
            assert (
                verify.get(
                    PaymentUser,
                    self.PRE_WORK_USER,
                )
                is not None
            )
        finally:
            verify.close()


# =====================================================
# D. SQLSTATE / CONSTRAINT CLASSIFICATION PROOF
# =====================================================


class TestUniqueViolationClassification:
    """Bukti klasifikasi tepat: hanya SQLSTATE 23505
    pada uq_broadcast_jobs_idempotency_key yang
    dianggap idempotency collision."""

    def _duplicate_key_error(
        self, engine, key
    ):
        """IntegrityError nyata dari PostgreSQL untuk
        unique index idempotency."""
        session = Session(engine)

        try:
            session.add(
                make_broadcast_job(key)
            )
            session.commit()

            session.add(
                make_broadcast_job(key)
            )

            with pytest.raises(
                IntegrityError
            ) as exc_info:
                session.flush()

            return exc_info.value

        finally:
            session.rollback()
            session.close()

    def test_target_unique_violation_is_classified(
        self, pg, schema_engine
    ):
        exc = self._duplicate_key_error(
            schema_engine,
            "b09b-sqlstate-probe-1",
        )

        orig = exc.orig

        assert (
            str(
                getattr(
                    orig, "sqlstate", ""
                )
            )
            == UNIQUE_VIOLATION_SQLSTATE
        ), (
            "sqlstate="
            f"{getattr(orig, 'sqlstate', None)!r}"
        )

        assert (
            str(orig.diag.constraint_name)
            == IDEMPOTENCY_UNIQUE_CONSTRAINT
        )

        assert (
            _is_idempotency_unique_violation(exc)
            is True
        )

    def test_check_violation_is_not_classified(
        self, pg, schema_engine
    ):
        """CHECK violation (23514) wajib TIDAK
        dianggap idempotency collision."""
        session = Session(schema_engine)

        try:
            with pytest.raises(
                IntegrityError
            ) as exc_info:
                session.execute(
                    text(
                        "INSERT INTO "
                        "broadcast_jobs ("
                        "idempotency_key, "
                        "template_id, audience, "
                        "audience_package_id, "
                        "status, template_name, "
                        "media_type, caption, "
                        "target_count, sent_count, "
                        "failed_count, "
                        "skipped_count, "
                        "created_by, reason"
                        ") VALUES ("
                        "'b09b-check-probe', "
                        ":tpl, 'package', NULL, "
                        "'planned', 'P', 'text', "
                        "'b', 0, 0, 0, 0, "
                        ":owner, 'probe'"
                        ")"
                    ),
                    {
                        "tpl": TEMPLATE_ID,
                        "owner": OWNER_ID,
                    },
                )
                session.flush()

            exc = exc_info.value

            assert (
                str(
                    getattr(
                        exc.orig,
                        "sqlstate",
                        "",
                    )
                )
                == "23514"
            )

            assert (
                _is_idempotency_unique_violation(
                    exc
                )
                is False
            )

        finally:
            session.rollback()
            session.close()

    def test_other_unique_violation_is_not_classified(
        self, pg, schema_engine
    ):
        """Unique violation pada constraint LAIN
        (bukan idempotency key) tidak boleh
        dianggap replay."""
        session = Session(schema_engine)

        try:
            session.add_all(
                [
                    BroadcastJobRecipient(
                        job_id=888001,
                        user_id=1,
                        status="planned",
                    ),
                    BroadcastJobRecipient(
                        job_id=888001,
                        user_id=1,
                        status="planned",
                    ),
                ]
            )

            with pytest.raises(
                IntegrityError
            ) as exc_info:
                session.flush()

            exc = exc_info.value

            assert (
                str(
                    getattr(
                        exc.orig,
                        "sqlstate",
                        "",
                    )
                )
                == UNIQUE_VIOLATION_SQLSTATE
            )

            assert (
                str(
                    exc.orig.diag.constraint_name
                )
                == "uq_broadcast_job_recipient"
            )

            assert (
                _is_idempotency_unique_violation(
                    exc
                )
                is False
            )

        finally:
            session.rollback()
            session.close()

    def test_not_null_violation_is_not_classified(
        self, pg, schema_engine
    ):
        """NOT NULL / FK / lain-lain: dst."""
        session = Session(schema_engine)

        try:
            with pytest.raises(
                IntegrityError
            ) as exc_info:
                session.execute(
                    text(
                        "INSERT INTO "
                        "broadcast_jobs ("
                        "idempotency_key, "
                        "audience, status, "
                        "template_name, "
                        "media_type, caption, "
                        "target_count, sent_count, "
                        "failed_count, "
                        "skipped_count, reason"
                        ") VALUES ("
                        "'b09b-null-probe', "
                        "'all_users', 'planned', "
                        "'P', 'text', 'b', "
                        "0, 0, 0, 0, 'probe'"
                        ")"
                    )
                )
                session.flush()

            assert (
                _is_idempotency_unique_violation(
                    exc_info.value
                )
                is False
            )

        finally:
            session.rollback()
            session.close()

    def test_service_reraises_unrelated_integrity_error(
        self, pg, schema_engine
    ):
        """IntegrityError non-idempotency pada jalur
        ``create_broadcast_job()`` WAJIB naik apa
        adanya, bukan ditelan sebagai replay/conflict.

        Jalur yang benar-benar dieksekusi:

        1. Sequence broadcast_jobs.id dimajukan supaya
           id job berikutnya DIKETAHUI (``next_id``).
        2. Satu row broadcast_job_recipients disiapkan
           lebih dulu dengan ``(next_id, 7001)``.
        3. ``create_broadcast_job()`` dipanggil dengan
           payload yang SAH dan idempotency_key yang
           belum pernah dipakai, sehingga pre-check
           idempotency lolos dan service masuk ke
           SAVEPOINT.
        4. Di dalam SAVEPOINT service menyisipkan job
           (id = next_id) lalu recipient untuk 7001,
           yang menabrak ``uq_broadcast_job_recipient``
           - constraint yang TIDAK ada hubungannya
           dengan idempotency key.

        Yang dibuktikan: exception yang keluar dari
        ``create_broadcast_job()`` adalah objek
        IntegrityError yang sama, SQLSTATE 23505 pada
        constraint recipient, BUKAN
        BroadcastIdempotencyConflictError, dan job tidak
        ikut tersimpan.
        """
        session = Session(
            schema_engine,
            expire_on_commit=False,
        )

        try:
            owner = session.get(
                AdminUser, OWNER_ID
            )

            assert owner is not None

            # 1. id job berikutnya dibuat deterministik.
            current = int(
                session.execute(
                    text(
                        "SELECT nextval("
                        "pg_get_serial_sequence("
                        "'broadcast_jobs', 'id'))"
                    )
                ).scalar()
            )

            next_id = current + 1

            # 2. Ranjau pada constraint LAIN.
            session.add(
                BroadcastJobRecipient(
                    job_id=next_id,
                    user_id=7001,
                    status="planned",
                )
            )
            session.flush()

            key = "b09b-unrelated-ie-1"

            # Pre-check idempotency harus lolos.
            assert (
                session.scalar(
                    select(
                        func.count()
                    )
                    .select_from(BroadcastJob)
                    .where(
                        BroadcastJob
                        .idempotency_key
                        == key
                    )
                )
                == 0
            )

            payload = _payload(
                idempotency_key=key
            )

            # 3 + 4. Jalur service yang nyata.
            with pytest.raises(
                IntegrityError
            ) as exc_info:
                create_broadcast_job(
                    db=session,
                    owner=owner,
                    payload=payload,
                )

            exc = exc_info.value

            # Error naik apa adanya: masih
            # IntegrityError, bukan dibungkus atau
            # diubah menjadi conflict/replay.
            assert not isinstance(
                exc,
                (
                    BroadcastIdempotencyConflictError
                ),
            )

            assert (
                str(
                    getattr(
                        exc.orig,
                        "sqlstate",
                        "",
                    )
                )
                == UNIQUE_VIOLATION_SQLSTATE
            ), (
                "sqlstate="
                f"{getattr(exc.orig, 'sqlstate', None)!r}"
            )

            # Constraint yang gagal BUKAN idempotency
            # key.
            constraint = str(
                exc.orig.diag.constraint_name
            )

            assert (
                constraint
                == "uq_broadcast_job_recipient"
            ), constraint

            assert (
                constraint
                != IDEMPOTENCY_UNIQUE_CONSTRAINT
            )

            # Dan klasifikasi service memang menolak
            # menyebutnya idempotency collision.
            assert (
                _is_idempotency_unique_violation(
                    exc
                )
                is False
            ), (
                "IntegrityError dari constraint lain "
                "salah diklasifikasikan sebagai "
                "idempotency collision"
            )

            # SAVEPOINT rollback: job tidak tersimpan.
            session.rollback()

            verify = Session(schema_engine)
            try:
                assert (
                    verify.scalar(
                        select(
                            func.count()
                        )
                        .select_from(
                            BroadcastJob
                        )
                        .where(
                            BroadcastJob
                            .idempotency_key
                            == key
                        )
                    )
                    == 0
                ), (
                    "Job ikut tersimpan padahal "
                    "IntegrityError seharusnya "
                    "membatalkan SAVEPOINT"
                )
            finally:
                verify.close()

        finally:
            session.rollback()
            session.close()

    def test_non_integrity_error_is_never_classified(
        self,
    ):
        plain = IntegrityError(
            statement="probe",
            params={},
            orig=Exception(
                "no diagnostics"
            ),
        )

        assert (
            _is_idempotency_unique_violation(
                plain
            )
            is False
        )


class TestLoserSessionRemainsUsableAfterPrecheckReplay:
    def test_session_usable_after_precheck_replay(
        self, pg, schema_engine
    ):
        """Jalur PRE-CHECK replay, BUKAN collision.

        Winner sudah commit sebelum session kedua
        memanggil ``create_broadcast_job()``, sehingga
        pre-check SELECT langsung melihat winner dan
        service mengembalikan replay TANPA pernah
        menyentuh unique index. Tidak ada IntegrityError
        dan tidak ada SAVEPOINT rollback di sini.

        Yang dibuktikan: setelah replay, session masih
        dapat membaca, menulis job baru, commit, dan
        pekerjaan yang sudah ada di transaction-nya
        tidak hilang.

        Bukti recovery SAVEPOINT pada collision NYATA
        (loser terblokir di unique index winner) ada di
        ``TestPostgresBlockingUniqueRace``.
        """
        winner_session = Session(
            schema_engine,
            expire_on_commit=False,
        )
        loser_session = Session(
            schema_engine,
            expire_on_commit=False,
        )

        try:
            # Pekerjaan lain yang sudah ada di
            # transaction pemanggil sebelum replay.
            loser_session.add(
                PaymentUser(
                    user_id=7500,
                    first_name=(
                        "pre-existing-work"
                    ),
                )
            )
            loser_session.flush()

            winner_session.add(
                BroadcastJob(
                    idempotency_key=(
                        "b09b-pg-key-12345678"
                    ),
                    template_id=TEMPLATE_ID,
                    audience="all_users",
                    status="planned",
                    template_name=(
                        "B09B PG Template"
                    ),
                    media_type="text",
                    caption="pg caption",
                    target_count=0,
                    sent_count=0,
                    failed_count=0,
                    skipped_count=0,
                    created_by=OWNER_ID,
                    reason=(
                        "b09b postgres reason"
                    ),
                )
            )
            winner_session.commit()

            # Session kedua memakai key yang sama
            # SETELAH winner commit: pre-check SELECT
            # melihat winner, jadi ini replay biasa,
            # bukan unique collision.
            row, created = (
                create_broadcast_job(
                    db=loser_session,
                    owner=(
                        loser_session.get(
                            AdminUser,
                            OWNER_ID,
                        )
                    ),
                    payload=_payload(),
                )
            )

            assert created is False
            assert row is not None

            # Session masih bisa membaca.
            assert (
                _job_count(loser_session)
                == 1
            )

            # Dan masih bisa menulis + commit
            # pekerjaan baru.
            follow_up, follow_created = (
                create_broadcast_job(
                    db=loser_session,
                    owner=(
                        loser_session.get(
                            AdminUser,
                            OWNER_ID,
                        )
                    ),
                    payload=_payload(
                        idempotency_key=(
                            "b09b-pg-after-"
                            "replay-1"
                        ),
                    ),
                )
            )

            assert follow_created is True
            loser_session.commit()

            verify = Session(
                schema_engine
            )
            try:
                assert (
                    _job_count(verify)
                    == 2
                )

                # Pekerjaan pre-existing tidak
                # boleh hilang.
                assert (
                    verify.get(
                        PaymentUser, 7500
                    )
                    is not None
                )
            finally:
                verify.close()

        finally:
            winner_session.close()
            loser_session.close()


# =====================================================
# F. REAL DB CHECK CONSTRAINTS
# =====================================================


class TestPostgresAudienceConstraint:
    """Direct INSERT, bypass Pydantic dan service,
    supaya benar-benar DB yang menolak."""

    def _insert(
        self,
        session,
        *,
        key,
        audience,
        package_id,
    ):
        session.execute(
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
                "'planned', 'PG', 'text', "
                "'body', 0, 0, 0, 0, "
                ":created_by, 'constraint test'"
                ")"
            ),
            {
                "key": key,
                "template_id": TEMPLATE_ID,
                "audience": audience,
                "package_id": package_id,
                "created_by": OWNER_ID,
            },
        )

    def test_d_package_without_package_id_rejected(
        self, pg
    ):
        with pytest.raises(
            IntegrityError
        ) as exc_info:
            self._insert(
                pg,
                key="pg-bad-pkg-null",
                audience="package",
                package_id=None,
            )
            pg.flush()

        assert (
            "ck_broadcast_jobs_"
            "package_id_consistency"
            in str(exc_info.value)
        )

        pg.rollback()

    @pytest.mark.parametrize(
        "audience",
        [
            "all_users",
            "active_members",
            "pending",
        ],
    )
    def test_d_non_package_with_package_id_rejected(
        self, pg, audience
    ):
        with pytest.raises(
            IntegrityError
        ) as exc_info:
            self._insert(
                pg,
                key=(
                    "pg-bad-nonpkg-"
                    f"{audience}"
                ),
                audience=audience,
                package_id=PACKAGE_A,
            )
            pg.flush()

        assert (
            "ck_broadcast_jobs_"
            "package_id_consistency"
            in str(exc_info.value)
        )

        pg.rollback()

    def test_d_invalid_audience_value_rejected(
        self, pg
    ):
        with pytest.raises(
            IntegrityError
        ) as exc_info:
            self._insert(
                pg,
                key="pg-bad-audience",
                audience="nonexistent",
                package_id=None,
            )
            pg.flush()

        assert (
            "ck_broadcast_jobs_audience"
            in str(exc_info.value)
        )

        pg.rollback()

    @pytest.mark.parametrize(
        "audience,package_id",
        [
            ("all_users", None),
            ("active_members", None),
            ("pending", None),
            ("package", PACKAGE_A),
        ],
    )
    def test_d_valid_combinations_accepted(
        self, pg, audience, package_id
    ):
        self._insert(
            pg,
            key=(
                "pg-good-"
                f"{audience}-"
                f"{package_id}"
            ),
            audience=audience,
            package_id=package_id,
        )
        pg.commit()

        stored = pg.scalar(
            select(
                BroadcastJob
            ).where(
                BroadcastJob.audience
                == audience
            )
        )

        assert stored is not None
        assert (
            stored.audience_package_id
            == package_id
        )

    def test_d_duplicate_idempotency_key_rejected(
        self, pg
    ):
        self._insert(
            pg,
            key="pg-dup-key",
            audience="all_users",
            package_id=None,
        )
        pg.commit()

        with pytest.raises(
            IntegrityError
        ) as exc_info:
            self._insert(
                pg,
                key="pg-dup-key",
                audience="all_users",
                package_id=None,
            )
            pg.flush()

        assert (
            "uq_broadcast_jobs_"
            "idempotency_key"
            in str(exc_info.value)
        )

        pg.rollback()


# =====================================================
# G. PENDING AUDIENCE ON REAL POSTGRES
# =====================================================


class TestPostgresPendingAudience:
    def test_pending_derived_from_transactions_only(
        self, pg
    ):
        # user_id 8001 sengaja TIDAK punya row
        # di tabel users.
        pg.add_all(
            [
                PaymentTransaction(
                    user_id=8001,
                    status="pending",
                ),
                PaymentTransaction(
                    user_id=7001,
                    status="pending",
                ),
                PaymentTransaction(
                    user_id=7002,
                    status="approved",
                ),
                PaymentTransaction(
                    user_id=None,
                    status="pending",
                ),
            ]
        )
        pg.commit()

        ids = resolve_recipient_ids(
            pg, "pending"
        )

        assert ids == [7001, 8001]

    def test_pending_excludes_blocklist_and_staff(
        self, pg
    ):
        pg.add_all(
            [
                PaymentTransaction(
                    user_id=8101,
                    status="pending",
                ),
                PaymentTransaction(
                    user_id=8102,
                    status="pending",
                ),
                PaymentTransaction(
                    user_id=8103,
                    status="pending",
                ),
            ]
        )
        pg.add(
            BotBlocklist(
                user_id=8102,
                reason="pg block",
                is_blocked=True,
            )
        )
        pg.add(
            PaymentBotAdmin(
                id=8103,
                nama="pg staff",
            )
        )
        pg.commit()

        ids = resolve_recipient_ids(
            pg, "pending"
        )

        assert ids == [8101]


# =====================================================
# H. BLOCKLIST FINAL STATE PERSISTENCE
# =====================================================


class TestPostgresBlocklistPersistence:
    def test_e_blocked_recipient_persisted_as_skipped(
        self, pg, schema_engine, monkeypatch
    ):
        """plan -> block -> worker -> zero Telegram
        -> commit -> reload dari DB.

        Membuktikan skipped state, skipped_count,
        dan status job akhir benar-benar tersimpan,
        bukan hanya ada di memory session."""
        owner = pg.get(
            AdminUser, OWNER_ID
        )

        job, created = (
            create_broadcast_job(
                db=pg,
                owner=owner,
                payload=_payload(
                    idempotency_key=(
                        "b09b-pg-blocklist-1"
                    ),
                ),
            )
        )

        assert created is True
        assert job.target_count == 3

        planned_ids = sorted(
            pg.scalars(
                select(
                    BroadcastJobRecipient
                    .user_id
                ).where(
                    BroadcastJobRecipient
                    .job_id
                    == job.id
                )
            ).all()
        )
        assert planned_ids == [
            7001,
            7002,
            7003,
        ]

        # Blokir salah satu recipient SETELAH
        # planning.
        pg.add(
            BotBlocklist(
                user_id=7002,
                reason=(
                    "blocked after planning"
                ),
                is_blocked=True,
            )
        )

        job.status = "processing"
        job.started_at = datetime.now(
            timezone.utc
        )
        pg.commit()

        telegram_calls = []

        def _fake_send(**kwargs):
            telegram_calls.append(kwargs)
            return {
                "ok": True,
                "message_id": 1,
            }

        monkeypatch.setattr(
            "app.services."
            "broadcast_worker_service"
            ".send_broadcast_snapshot",
            _fake_send,
        )

        # Proses seluruh recipient.
        while True:
            claimed = (
                claim_next_broadcast_recipient(
                    pg, job_id=job.id
                )
            )

            if claimed is None:
                break

            process_broadcast_recipient(
                db=pg,
                client=None,
                job=job,
                recipient=claimed,
                max_attempts=1,
                retry_base_seconds=0,
            )

        refresh_broadcast_job_counters(
            pg, job=job
        )
        pg.commit()

        # Recipient terblokir tidak boleh
        # menghasilkan Telegram call.
        called_user_ids = {
            call["user_id"]
            for call in telegram_calls
        }
        assert (
            7002 not in called_user_ids
        )
        assert called_user_ids == {
            7001,
            7003,
        }

        job_id = job.id

        # Reload dari DB lewat session baru.
        pg.expunge_all()

        verify = Session(schema_engine)
        try:
            stored_job = verify.get(
                BroadcastJob, job_id
            )

            assert (
                stored_job is not None
            )
            assert (
                stored_job.skipped_count
                == 1
            )
            assert (
                stored_job.sent_count == 2
            )
            assert (
                stored_job.failed_count
                == 0
            )
            assert (
                stored_job.status
                == "completed"
            )
            assert (
                stored_job.completed_at
                is not None
            )

            blocked_row = verify.scalar(
                select(
                    BroadcastJobRecipient
                ).where(
                    BroadcastJobRecipient
                    .job_id
                    == job_id,
                    BroadcastJobRecipient
                    .user_id
                    == 7002,
                )
            )

            assert (
                blocked_row is not None
            )
            assert (
                blocked_row.status
                == "skipped"
            )
            assert (
                "BLOCKED_BEFORE_SEND"
                in blocked_row.last_error
            )
            assert (
                blocked_row.sent_at
                is None
            )

            sent_rows = list(
                verify.scalars(
                    select(
                        BroadcastJobRecipient
                    ).where(
                        BroadcastJobRecipient
                        .job_id
                        == job_id,
                        BroadcastJobRecipient
                        .status
                        == "sent",
                    )
                ).all()
            )

            assert len(sent_rows) == 2
            assert sorted(
                row.user_id
                for row in sent_rows
            ) == [7001, 7003]

        finally:
            verify.close()


# =====================================================
# I. RETRY MUST RE-CHECK LIVE BLOCKLIST (PostgreSQL)
# =====================================================


class TestPostgresBlocklistDuringBackoff:
    """Blocker B09B #4 on real PostgreSQL.

    Blocklist adalah state DATABASE, bukan state
    in-memory session. Test ini membuktikan retry
    membaca ulang blocklist yang dikomit oleh SESSION
    LAIN selama backoff RetryAfter, sehingga Telegram
    tidak pernah dipanggil untuk kedua kalinya.

    Sleep di-inject: tidak ada tidur nyata.
    """

    def test_retry_cancelled_when_block_committed_during_backoff(
        self,
        pg,
        schema_engine,
        monkeypatch,
    ):
        owner = pg.get(
            AdminUser, OWNER_ID
        )

        job, created = create_broadcast_job(
            db=pg,
            owner=owner,
            payload=_payload(
                idempotency_key=(
                    "b09b-pg-retry-block-1"
                ),
            ),
        )

        assert created is True
        assert job.target_count == 3

        # Hanya user 7001 yang tersisa planned;
        # sisanya ditandai skipped lebih dulu supaya
        # job berakhir hanya dengan satu recipient
        # yang diproses di test ini.
        for extra in pg.scalars(
            select(
                BroadcastJobRecipient
            ).where(
                BroadcastJobRecipient.job_id
                == job.id,
                BroadcastJobRecipient.user_id
                != 7001,
            )
        ).all():
            extra.status = "skipped"
            extra.last_error = (
                "pruned by test"
            )

        job.status = "processing"
        job.started_at = datetime.now(
            timezone.utc
        )
        pg.commit()

        claimed = claim_next_broadcast_recipient(
            pg, job_id=job.id
        )
        assert claimed is not None
        assert claimed.user_id == 7001
        assert claimed.status == "sending"

        telegram_calls = []
        sleeps = []
        blocked_flag = {"done": False}

        def _fake_send(**kwargs):
            telegram_calls.append(kwargs)

            if len(telegram_calls) == 1:
                raise TelegramApiError(
                    "rate",
                    error_code=429,
                    retry_after=5,
                )

            return {
                "ok": True,
                "message_id": 1,
            }

        def _fake_sleep(seconds):
            sleeps.append(seconds)

            if not blocked_flag["done"]:
                # ---- SESSION LAIN memblokir + commit ----
                other = Session(schema_engine)
                try:
                    other.add(
                        BotBlocklist(
                            user_id=7001,
                            reason=(
                                "blocked during "
                                "backoff"
                            ),
                            is_blocked=True,
                        )
                    )
                    other.commit()
                finally:
                    other.close()

                blocked_flag["done"] = True

        monkeypatch.setattr(
            _worker_module,
            "send_broadcast_snapshot",
            _fake_send,
        )
        monkeypatch.setattr(
            _worker_module.time,
            "sleep",
            _fake_sleep,
        )

        result = process_broadcast_recipient(
            db=pg,
            client=None,
            job=job,
            recipient=claimed,
            max_attempts=3,
            retry_base_seconds=1,
        )

        # ---- retry dibatalkan ----
        assert result is False
        assert len(telegram_calls) == 1
        assert sleeps == [5]
        assert (
            blocked_flag["done"] is True
        )

        # ---- recipient skipped, belum pernah terkirim ----
        assert claimed.status == "skipped"
        assert (
            "BLOCKED_BEFORE_RETRY"
            in claimed.last_error
        )
        assert claimed.sent_at is None

        refresh_broadcast_job_counters(
            pg, job=job
        )
        pg.commit()

        # ---- counters / job final state ----
        assert job.sent_count == 0
        assert job.failed_count == 0
        assert job.skipped_count == 3
        assert job.status == "completed"
        assert job.completed_at is not None

        job_id = job.id
        pg.expunge_all()

        # ---- reload dari DB ----
        verify = Session(schema_engine)
        try:
            stored_job = verify.get(
                BroadcastJob, job_id
            )
            assert stored_job is not None
            assert stored_job.sent_count == 0
            assert stored_job.failed_count == 0
            assert (
                stored_job.skipped_count == 3
            )
            assert (
                stored_job.status
                == "completed"
            )

            blocked_row = verify.scalar(
                select(
                    BroadcastJobRecipient
                ).where(
                    BroadcastJobRecipient
                    .job_id
                    == job_id,
                    BroadcastJobRecipient
                    .user_id
                    == 7001,
                )
            )

            assert blocked_row is not None
            assert (
                blocked_row.status
                == "skipped"
            )
            assert (
                "BLOCKED_BEFORE_RETRY"
                in blocked_row.last_error
            )
            assert blocked_row.sent_at is None

        finally:
            verify.close()


class TestPostgresCancelLifecycle:
    """B09D lifecycle: safe cancel on real PostgreSQL.

    Cancel MUST take a row lock before deciding the state
    transition. These tests prove the DB-level behavior:
    terminal states fail closed with no mutation, and a
    planned job is cancelled with a truthful
    ``skipped_count`` derived from recipients that were
    actually ``planned``.
    """

    def _planned_job(self, pg, key):
        owner = pg.get(AdminUser, OWNER_ID)

        job, created = create_broadcast_job(
            db=pg,
            owner=owner,
            payload=_payload(
                idempotency_key=key,
            ),
        )

        assert created is True
        assert job.target_count == 3

        return owner, job

    def test_cancel_planned_counts_only_planned(
        self, pg, schema_engine
    ):
        owner, job = self._planned_job(
            pg, "b09d-pg-cancel-1"
        )

        # Satu recipient sudah final sebelum cancel,
        # jadi hanya dua yang boleh dihitung skipped.
        final = pg.scalar(
            select(BroadcastJobRecipient).where(
                BroadcastJobRecipient.job_id
                == job.id,
                BroadcastJobRecipient.user_id
                == 7001,
            )
        )
        final.status = "sent"
        final.sent_at = datetime.now(
            timezone.utc
        )
        pg.commit()

        cancelled = cancel_broadcast_job(
            db=pg,
            owner=owner,
            job=job,
            reason="b09d cancel planned",
        )

        assert cancelled.status == "cancelled"
        assert cancelled.skipped_count == 2
        assert cancelled.cancelled_at is not None

        pg.commit()

        job_id = job.id
        pg.expunge_all()

        verify = Session(schema_engine)
        try:
            rows = list(
                verify.scalars(
                    select(
                        BroadcastJobRecipient
                    )
                    .where(
                        BroadcastJobRecipient
                        .job_id
                        == job_id
                    )
                    .order_by(
                        BroadcastJobRecipient
                        .user_id
                    )
                ).all()
            )

            by_user = {
                row.user_id: row for row in rows
            }

            # Recipient yang sudah ``sent`` TIDAK
            # ditimpa menjadi ``skipped``.
            assert (
                by_user[7001].status == "sent"
            )

            assert (
                by_user[7002].status
                == "skipped"
            )
            assert (
                by_user[7003].status
                == "skipped"
            )

            stored = verify.get(
                BroadcastJob, job_id
            )
            assert (
                stored.status == "cancelled"
            )
            assert (
                stored.skipped_count == 2
            )
            assert (
                stored.sent_count == 0
            )

        finally:
            verify.close()

    def test_cancel_processing_fails_closed(
        self, pg, schema_engine
    ):
        """A job already claimed by a worker must NOT be
        cancellable: cancelling it would misreport a live
        run as cancelled while sends continue."""
        owner, job = self._planned_job(
            pg, "b09d-pg-cancel-2"
        )

        job.status = "processing"
        job.started_at = datetime.now(
            timezone.utc
        )
        pg.commit()

        with pytest.raises(
            BroadcastJobInvalidStateError
        ):
            cancel_broadcast_job(
                db=pg,
                owner=owner,
                job=job,
                reason="b09d cancel processing",
            )

        pg.rollback()

        job_id = job.id

        verify = Session(schema_engine)
        try:
            stored = verify.get(
                BroadcastJob, job_id
            )

            assert stored is not None
            assert (
                stored.status == "processing"
            )
            assert stored.cancelled_at is None

            # Tidak ada recipient yang menjadi
            # skipped oleh cancel yang ditolak.
            skipped = verify.scalar(
                select(
                    func.count(
                        BroadcastJobRecipient.id
                    )
                ).where(
                    BroadcastJobRecipient.job_id
                    == job_id,
                    BroadcastJobRecipient.status
                    == "skipped",
                )
            )

            assert int(skipped) == 0

        finally:
            verify.close()
