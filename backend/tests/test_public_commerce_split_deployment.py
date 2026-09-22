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
