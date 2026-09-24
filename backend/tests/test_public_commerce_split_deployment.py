from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def _read(relative_path: str) -> str:
    return (ROOT / relative_path).read_text(encoding="utf-8")


def test_netlify_build_is_scoped_to_frontend_and_public_mode():
    text = _read("netlify.toml")

    assert 'base = "frontend"' in text
    assert 'command = "npm run build"' in text
    assert 'publish = ".next"' in text
    assert 'NEXT_PUBLIC_DEPLOYMENT_MODE = "public-storefront"' in text
    assert "DATABASE_URL" not in text
    assert "TELEGRAM_PAYMENT_BOT_TOKEN" not in text
    assert "COMMERCE_PAYMENT_GATEWAY_API_KEY" not in text


def test_public_storefront_blocks_private_routes_and_requires_api_base():
    config = _read("frontend/next.config.ts")

    assert 'deploymentMode === "public-storefront"' in config
    assert "NEXT_PUBLIC_API_BASE_URL is required" in config
    assert "https://api.viralinmas.biz.id/api/v1" in config
    for route in ('"/admin"', '"/admin/:path*"', '"/login"', '"/app"', '"/app/:path*"'):
        assert f"source: {route}" in config


def test_public_shell_omits_admin_portal_links_in_public_mode():
    shell = _read("frontend/components/public-shell.tsx")

    assert "NEXT_PUBLIC_DEPLOYMENT_MODE" in shell
    assert shell.count("!isPublicStorefront") == 2


def test_split_api_nginx_only_proxies_to_loopback_backend():
    text = _read("deploy/nginx/api.viralinmas.biz.id.conf")

    assert "server_name api.viralinmas.biz.id;" in text
    assert "proxy_pass http://127.0.0.1:8000;" in text
    assert "proxy_set_header X-Forwarded-Proto $scheme;" in text
    assert "autoindex off;" in text
    assert "frontend_web" not in text
    assert "router.viralinmas.biz.id" not in text
    assert "http2 on;" not in text
    assert "listen 443 ssl http2;" in text


def test_split_backend_template_is_exact_origin_and_fail_closed():
    text = _read("deploy/split-backend.env.example")

    assert "APP_ENV=production" in text
    assert "FRONTEND_ORIGIN=https://viralinmas.biz.id" in text
    assert "CSRF_ALLOWED_ORIGINS=https://viralinmas.biz.id" in text
    assert "TELEGRAM_LIVE_EXECUTION=false" in text
    assert "TELEGRAM_MEMBERSHIP_EXECUTION_ENABLED=false" in text
    assert "TELEGRAM_TRANSACTION_EXECUTION_ENABLED=false" in text
    assert "TELEGRAM_SUPPORT_EXECUTION_ENABLED=false" in text
    assert "TELEGRAM_BROADCAST_EXECUTION_ENABLED=false" in text
    assert "COMMERCE_PAYMENT_GATEWAY_ENABLED=false" in text
    assert "COMMERCE_PAYMENT_GATEWAY_SANDBOX_MODE=true" in text
    assert "NEXT_PUBLIC_API_BASE_URL" not in text


def test_customer_login_runtime_has_dedicated_pm2_and_complete_env_contract():
    pm2 = _read("deploy/pm2/ecosystem.config.js")
    assert 'name: "viralinmas-login-bot"' in pm2
    assert 'args: "scripts/run_customer_login_bot.py"' in pm2
    assert pm2.count('args: "scripts/run_customer_login_bot.py"') == 1
    assert 'name: "payment-bot"' in pm2
    assert 'args: "main.py"' in pm2

    required_names = (
        "CUSTOMER_TELEGRAM_LOGIN_REQUEST_TTL_MINUTES",
        "CUSTOMER_TELEGRAM_AUTH_BOT_KEY",
        "CUSTOMER_TELEGRAM_PROOF_KEY_ID",
        "CUSTOMER_TELEGRAM_PROOF_SECRET",
        "CUSTOMER_TELEGRAM_PROOF_MAX_SKEW_SECONDS",
        "CUSTOMER_TELEGRAM_LOGIN_BOT_TOKEN",
        "CUSTOMER_TELEGRAM_LOGIN_BOT_WEB_URL",
        "CUSTOMER_TELEGRAM_LOGIN_BOT_POLL_INTERVAL_SECONDS",
        "CUSTOMER_TELEGRAM_LOGIN_BOT_POLL_TIMEOUT_SECONDS",
    )
    for relative_path in (
        "backend/.env.example",
        "deploy/production-web.env.example",
        "deploy/split-backend.env.example",
    ):
        text = _read(relative_path)
        for name in required_names:
            assert f"{name}=" in text

    web_template = _read("deploy/production-web.env.example")
    assert "CUSTOMER_TELEGRAM_LOGIN_BOT_TOKEN=\n" in web_template
    assert "CUSTOMER_TELEGRAM_PROOF_SECRET=\n" in web_template

    preflight_contract = _read("deploy/scripts/production-common.sh")
    for name in (
        "CUSTOMER_TELEGRAM_AUTH_BOT_KEY",
        "CUSTOMER_TELEGRAM_PROOF_KEY_ID",
        "CUSTOMER_TELEGRAM_PROOF_SECRET",
        "CUSTOMER_TELEGRAM_LOGIN_BOT_TOKEN",
        "CUSTOMER_TELEGRAM_LOGIN_BOT_WEB_URL",
    ):
        assert name in preflight_contract

    frontend_template = _read("frontend/.env.local.example")
    assert "NEXT_PUBLIC_CUSTOMER_LOGIN_BOT_USERNAME=" in frontend_template


def test_nginx_124_templates_use_listener_http2_syntax():
    for path in (ROOT / "deploy" / "nginx").glob("*.conf"):
        text = path.read_text(encoding="utf-8")
        assert "http2 on;" not in text
        if "listen 443" in text:
            assert "listen 443 ssl http2;" in text
