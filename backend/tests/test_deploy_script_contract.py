from pathlib import Path


SCRIPT = (
    Path(__file__).resolve().parents[2]
    / "deploy"
    / "scripts"
    / "deploy-production.sh"
)
COMMON = SCRIPT.parent / "production-common.sh"
PREFLIGHT = SCRIPT.parent / "preflight-production.sh"


def test_deploy_script_orders_safety_gates():
    text = SCRIPT.read_text(encoding="utf-8")
    preflight = text.index("=== [1/7] Web split production preflight")
    backup = text.index("=== [2/7] Backup PostgreSQL")
    source = text.index("=== [3/7] Update source Web")
    dependencies = text.index("=== [4/7] Install dependensi backend")
    migration = text.index("=== [5/7] Inspect revision")
    services = text.index("=== [6/7] Start/reload Web VPS services")
    health = text.index("=== [7/7] Health checks")

    assert preflight < backup < source < dependencies < migration < services < health
    assert 'set -euo pipefail' in text
    assert 'pg_dump \\' in text
    assert 'alembic upgrade head' in text
    assert 'pm2 startOrReload' in text
    assert 'API health' in text


def test_deploy_script_isolates_current_web_split_services():
    text = SCRIPT.read_text(encoding="utf-8")

    assert "BOT_REPO_DIR" not in text
    assert "PAYMENT_ENV" not in text
    assert "check_payment_storage" not in text
    assert "payment-bot" not in text
    assert "9router" not in text
    assert "viralinmas-web" not in text
    assert "npm run build" not in text
    assert "pm2 save" not in text
    assert 'source "${WEB_ENV}"' in text
    assert '--only viralinmas-api,viralinmas-login-bot' in text
    assert "--update-env" in text
    assert 'pm2 pid viralinmas-api' in text
    assert 'pm2 pid viralinmas-login-bot' in text
    assert 'https://${API_DOMAIN}/api/v1/health' in text
    assert "Netlify storefront is an external deployment target" in text


def test_deploy_script_loads_web_environment_before_database_backup():
    text = SCRIPT.read_text(encoding="utf-8")

    preflight = text.index('"${SCRIPT_DIR}/preflight-production.sh"')
    load_environment = text.index("load_web_environment", preflight)
    validate_environment = text.index("validate_web_environment", load_environment)
    backup = text.index("=== [2/7] Backup PostgreSQL")

    assert preflight < load_environment < validate_environment < backup


def test_web_deploy_helpers_do_not_include_payment_bot_contracts():
    text = "\n".join(
        path.read_text(encoding="utf-8") for path in (COMMON, PREFLIGHT)
    )

    for forbidden in (
        "BOT_REPO_DIR",
        "PAYMENT_ENV",
        "load_payment_environment",
        "validate_payment_environment",
        "payment-bot",
    ):
        assert forbidden not in text

    assert "load_web_environment" in text
    assert "validate_web_environment" in text
