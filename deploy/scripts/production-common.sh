#!/usr/bin/env bash

set -euo pipefail

VIRALINMAS_ROOT="${VIRALINMAS_ROOT:-/root/viralinmas}"
WEB_REPO_DIR="${WEB_REPO_DIR:-${VIRALINMAS_ROOT}/viralinmas-web}"
# web.env → VIRALINMAS API + dedicated Customer Login Bot runtime
WEB_ENV="${WEB_ENV:-${VIRALINMAS_ROOT}/shared/web.env}"
PRODUCTION_DOMAIN="${PRODUCTION_DOMAIN:-viralinmas.biz.id}"
API_DOMAIN="${API_DOMAIN:-api.viralinmas.biz.id}"

fail() {
    echo "STOP: $*" >&2
    exit 1
}

require_command() {
    command -v "$1" >/dev/null 2>&1 \
        || fail "Command '$1' belum tersedia."
}

require_directory() {
    [ -d "$1" ] \
        || fail "Direktori belum tersedia: $1"
}

require_variable() {
    local name="$1"

    [ -n "${!name:-}" ] \
        || fail "Environment variable $name wajib diisi."
}

normalize_postgres_url() {
    printf '%s' "${1/postgresql+psycopg:\/\//postgresql:\/\/}"
}

api_health_is_ready() {
    python3.12 -c '
import json
import sys

body = json.load(sys.stdin)
data = body.get("data", {})
database = data.get("database", {})

ready = (
    body.get("success") is True
    and data.get("environment") == "production"
    and data.get("status") == "ok"
    and database.get("status") == "ok"
)

raise SystemExit(0 if ready else 1)
'
}

# ---------------------------------------------------------------------------
# Environment loading for the current Web VPS runtime.
# ---------------------------------------------------------------------------

load_web_environment() {
    [ -f "${WEB_ENV}" ] \
        || fail "Web environment belum tersedia: ${WEB_ENV}"

    if [ "$(stat -c '%a' "${WEB_ENV}")" != "600" ]; then
        fail "Permission ${WEB_ENV} harus 600."
    fi

    set -a
    # shellcheck disable=SC1090
    source "${WEB_ENV}"
    set +a
}

# ---------------------------------------------------------------------------
# Validation for FastAPI + the dedicated Customer Login Bot only.
# ---------------------------------------------------------------------------

validate_web_environment() {
    local required_variables=(
        APP_ENV
        DATABASE_URL
        FRONTEND_ORIGIN
        BOT_HEARTBEAT_SECRET
        TELEGRAM_PAYMENT_BOT_TOKEN
        TELEGRAM_PAYMENT_EXPECTED_BOT_ID
        CUSTOMER_TELEGRAM_AUTH_BOT_KEY
        CUSTOMER_TELEGRAM_PROOF_KEY_ID
        CUSTOMER_TELEGRAM_PROOF_SECRET
        CUSTOMER_TELEGRAM_LOGIN_BOT_TOKEN
        CUSTOMER_TELEGRAM_LOGIN_BOT_WEB_URL
    )

    local name

    for name in "${required_variables[@]}"; do
        require_variable "${name}"
    done

    [ "${APP_ENV}" = "production" ] \
        || fail "APP_ENV harus production."

    [ "${FRONTEND_ORIGIN}" = "https://${PRODUCTION_DOMAIN}" ] \
        || fail "FRONTEND_ORIGIN harus https://${PRODUCTION_DOMAIN}."

    [ "${NEXT_PUBLIC_API_BASE_URL:-/api/v1}" = "/api/v1" ] \
        || fail "NEXT_PUBLIC_API_BASE_URL harus /api/v1."

    [ "${BOT_HEARTBEAT_SECRET}" != "change-me-heartbeat" ] \
        || fail "BOT_HEARTBEAT_SECRET masih memakai nilai default."

    [[ "${TELEGRAM_PAYMENT_EXPECTED_BOT_ID}" =~ ^[1-9][0-9]*$ ]] \
        || fail "TELEGRAM_PAYMENT_EXPECTED_BOT_ID harus ID bot yang valid."

    local web_database_url
    web_database_url="$(normalize_postgres_url "${DATABASE_URL}")"

    [[ "${web_database_url}" == postgresql://* ]] \
        || fail "DATABASE_URL harus PostgreSQL."

    export PRODUCTION_POSTGRES_URL="${web_database_url}"
}
