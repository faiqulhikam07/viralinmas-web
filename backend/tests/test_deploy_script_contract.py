from pathlib import Path


SCRIPT = (
    Path(__file__).resolve().parents[2]
    / "deploy"
    / "scripts"
    / "deploy-production.sh"
)


def test_deploy_script_orders_safety_gates():
    text = SCRIPT.read_text(encoding="utf-8")
    preflight = text.index("=== [1/9] Production preflight")
    backup = text.index("=== [2/9] Backup PostgreSQL")
    source = text.index("=== [3/9] Update source")
    migration = text.index("=== [6/9] Inspect revision")
    build = text.index("=== [7/9] Build frontend")
    services = text.index("=== [8/9] Start/reload")
    health = text.index("=== [9/9] Health checks")

    assert preflight < backup < source < migration < build < services < health
    assert 'set -euo pipefail' in text
    assert 'pg_dump \\' in text
    assert 'alembic upgrade head' in text
    assert 'pm2 startOrReload' in text
    assert 'API health' in text
    assert 'Frontend health' in text
