#!/usr/bin/env bash

set -euo pipefail

VIRALINMAS_ROOT="${VIRALINMAS_ROOT:-/root/viralinmas}"
WEB_REPO_DIR="${WEB_REPO_DIR:-${VIRALINMAS_ROOT}/viralinmas-web}"
BOT_REPO_DIR="${BOT_REPO_DIR:-${VIRALINMAS_ROOT}/payment-bot}"
# web.env → VIRALINMAS Web/API runtime (FastAPI + frontend)
# payment.env → Telegram Payment Bot runtime (separate PM2 process)
# Both may set DATABASE_URL to the same PostgreSQL instance.
WEB_ENV="${WEB_ENV:-${VIRALINMAS_ROOT}/shared/web.env}"
PAYMENT_ENV="${PAYMENT_ENV:-${VIRALINMAS_ROOT}/shared/payment.env}"
PRODUCTION_DOMAIN="${PRODUCTION_DOMAIN:-viralinmas.biz.id}"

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
# Environment loading — each service loads its own env file.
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

load_payment_environment() {
    [ -f "${PAYMENT_ENV}" ] \
        || fail "Payment environment belum tersedia: ${PAYMENT_ENV}"

    if [ "$(stat -c '%a' "${PAYMENT_ENV}")" != "600" ]; then
        fail "Permission ${PAYMENT_ENV} harus 600."
    fi

    set -a
    # shellcheck disable=SC1090
    source "${PAYMENT_ENV}"
    set +a
}

# Backward-compatible helper: loads both env files.
load_production_environment() {
    load_web_environment
    load_payment_environment

    export NEXT_PUBLIC_API_BASE_URL="${NEXT_PUBLIC_API_BASE_URL:-/api/v1}"
    export TELEGRAM_PAYMENT_BOT_TOKEN="${TELEGRAM_PAYMENT_BOT_TOKEN:-${TOKEN:-}}"
}

# ---------------------------------------------------------------------------
# Validation — each service validates its own required vars.
# ---------------------------------------------------------------------------

validate_web_environment() {
    local required_variables=(
        APP_ENV
        DATABASE_URL
        FRONTEND_ORIGIN
        BOT_HEARTBEAT_SECRET
        TELEGRAM_PAYMENT_BOT_TOKEN
        TELEGRAM_PAYMENT_EXPECTED_BOT_ID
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

validate_payment_environment() {
    local required_variables=(
        APP_ENV
        DATABASE_URL
        TOKEN
        OWNER_IDS
        PAYMENT_STORAGE_BACKEND
        PAYMENT_DATABASE_URL
        SHARED_DATABASE_URL
    )

    local name

    for name in "${required_variables[@]}"; do
        require_variable "${name}"
    done

    [ "${APP_ENV}" = "production" ] \
        || fail "APP_ENV harus production."

    [ "${PAYMENT_STORAGE_BACKEND}" = "postgres" ] \
        || fail "PAYMENT_STORAGE_BACKEND production harus postgres."

    [ "${TELEGRAM_PAYMENT_BOT_TOKEN}" = "${TOKEN}" ] \
        || fail "TELEGRAM_PAYMENT_BOT_TOKEN dan TOKEN harus sama."

    local web_database_url
    local payment_database_url
    local shared_database_url

    web_database_url="$(normalize_postgres_url "${DATABASE_URL}")"
    payment_database_url="$(normalize_postgres_url "${PAYMENT_DATABASE_URL:-}")"
    shared_database_url="$(normalize_postgres_url "${SHARED_DATABASE_URL:-}")"

    [ "${payment_database_url}" = "${web_database_url}" ] \
        || fail "PAYMENT_DATABASE_URL harus menunjuk database yang sama dengan DATABASE_URL."

    [ "${shared_database_url}" = "${web_database_url}" ] \
        || fail "SHARED_DATABASE_URL harus menunjuk database yang sama dengan DATABASE_URL."

    case "${EXPIRY_NOTIFICATIONS_ENABLED:-false}" in
        true|false)
            ;;
        *)
            fail "EXPIRY_NOTIFICATIONS_ENABLED harus true atau false."
            ;;
    esac

    if [ "${EXPIRY_NOTIFICATIONS_ENABLED:-false}" != "true" ]; then
        echo "WARNING: Pengingat expiry H-3/H-1 masih dinonaktifkan."
    fi
}

# Backward-compatible helper: validates both. Requires both env files loaded.
validate_production_environment() {
    validate_web_environment
    validate_payment_environment
}
