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
