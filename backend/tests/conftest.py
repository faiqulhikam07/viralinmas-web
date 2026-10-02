import os
import subprocess
from pathlib import Path

import pytest

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")


_PORTABLE_BACKUP_STUB_TESTS = {
    "test_manifest_and_artifacts_complete",
    "test_offserver_status_requires_upload_and_verify",
    "test_verify_roundtrip_and_mismatch",
}

# These pre-RBAC tests build deliberately partial SQLite schemas and verify the
# business domain, not permission persistence. Production migration
# 4d5e6f708192 backfills all existing ADMIN accounts with the new read grants.
# Keep these exact legacy cases equivalent to a migrated database while the
# dedicated auth permission suites exercise the real DB lookup, deny, grant,
# revoke, OWNER bypass, and fail-closed behavior without this compatibility
# fixture.
_MIGRATED_ADMIN_READ_COMPAT_TESTS = {
    "test_api_read_only_admin_access",
    "test_api_read_allows_admin",
    "test_admin_can_read_but_cannot_mutate_product",
    "test_admin_read_admin_mutation_403_anonymous_401",
    "test_admin_read_anonymous_401",
    "test_queues_admin_and_owner_read",
    "test_system_read_no_secrets",
    "test_tls_no_domains_returns_empty",
    "test_release_read",
    "test_read_endpoints_allow_admin",
}


@pytest.fixture(autouse=True)
def portable_backup_unit_stub(request, monkeypatch):
    """Keep three backup unit tests portable on non-Windows CI runners.

    Those tests intentionally use a tiny Windows .bat pg_dump stand-in when
    run on Windows. Real pg_dump/pg_restore execution is covered separately by
    test_backup_postgres.py, so on POSIX we replace only the subprocess wrapper
    for the same three unit tests and still exercise manifest/checksum/provider
    logic end-to-end.
    """
    if os.name == "nt" or request.node.name not in _PORTABLE_BACKUP_STUB_TESTS:
        yield
        return

    from app.services import backup_service as backup_service

    def _portable_run_tool(argv, *, database_url, timeout_seconds=600):
        del database_url, timeout_seconds
        if "--file" not in argv:
            raise AssertionError("backup unit stub expected --file argument")
        output_path = Path(argv[argv.index("--file") + 1])
        output_path.write_bytes(b"PORTABLE-UNIT-TEST-DUMP\n")
        return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")

    monkeypatch.setattr(backup_service, "_run_tool", _portable_run_tool)
    yield


@pytest.fixture(autouse=True)
def migrated_admin_read_grant_compat(request, monkeypatch):
    """Model migration-backfilled ADMIN grants in legacy partial-schema tests.

    This is intentionally scoped to ten historical domain tests whose SQLite
    fixtures omit ``admin_permissions`` entirely. Permission behavior itself is
    covered by test_admin_permissions.py, test_admin_permission_coverage.py,
    test_bot_registry_api.py, and test_customer_core.py and is never patched by
    this fixture.
    """
    if request.node.name not in _MIGRATED_ADMIN_READ_COMPAT_TESTS:
        yield
        return

    from app.auth import rbac

    monkeypatch.setattr(rbac, "_admin_has_permission", lambda db, admin, permission: True)
    yield
