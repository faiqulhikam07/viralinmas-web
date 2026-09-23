#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "${SCRIPT_DIR}/production-common.sh"

BACKUP_DIR="${BACKUP_DIR:-${VIRALINMAS_ROOT}/backups/postgres}"
PM2_CONFIG="${WEB_REPO_DIR}/deploy/pm2/ecosystem.config.js"

[ "$(id -u)" -eq 0 ] \
    || fail "Jalankan deployment sebagai root."

update_repository() {
    local repository="$1"
    local worktree_status

    worktree_status="$(
        git -C "${repository}" status \
            --porcelain \
            --untracked-files=all
    )"

    if [ -n "${worktree_status}" ]; then
        fail "Ada perubahan yang belum disimpan di ${repository}."
    fi

    git -C "${repository}" fetch origin main
    git -C "${repository}" checkout main
    git -C "${repository}" pull --ff-only origin main
}

wait_for_url() {
    local name="$1"
    local url="$2"
    local attempt

    for ((attempt = 1; attempt <= 15; attempt++)); do
        if curl \
            --fail \
            --max-time 5 \
            --silent \
            --show-error \
            "${url}" >/dev/null; then
            echo "${name}: PASS"
            return 0
        fi

        sleep 2
    done

    fail "${name} tidak sehat setelah restart."
}

wait_for_api() {
    local name="$1"
    local url="$2"
    local attempt

    for ((attempt = 1; attempt <= 15; attempt++)); do
        if curl \
            --fail \
            --max-time 5 \
            --silent \
            --show-error \
            "${url}" \
            | api_health_is_ready 2>/dev/null
        then
            echo "${name}: PASS"
            return 0
        fi

        sleep 2
    done

    fail "${name} tidak siap setelah restart."
}

echo "=== [1/9] Production preflight ==="
"${SCRIPT_DIR}/preflight-production.sh"

echo "=== [2/9] Backup PostgreSQL sebelum release code ==="
install -d -m 700 "${BACKUP_DIR}"
backup_file="${BACKUP_DIR}/viralinmas-$(date -u +%Y%m%dT%H%M%SZ).dump"
(
    umask 077
    pg_dump \
        --dbname="${PRODUCTION_POSTGRES_URL}" \
        --format=custom \
        --file="${backup_file}"
)
echo "Database backup: ${backup_file}"

echo "=== [3/9] Update source web dan bot ==="
update_repository "${WEB_REPO_DIR}"
update_repository "${BOT_REPO_DIR}"

echo "=== [4/9] Install dependensi backend ==="
if [ ! -x "${WEB_REPO_DIR}/backend/.venv/bin/python" ]; then
    python3.12 -m venv "${WEB_REPO_DIR}/backend/.venv"
fi

"${WEB_REPO_DIR}/backend/.venv/bin/python" -m pip install \
    --requirement "${WEB_REPO_DIR}/backend/requirements.txt"

echo "=== [5/9] Install dependensi bot ==="
if [ ! -x "${BOT_REPO_DIR}/.venv/bin/python" ]; then
    python3.12 -m venv "${BOT_REPO_DIR}/.venv"
fi

"${BOT_REPO_DIR}/.venv/bin/python" -m pip install \
    --requirement "${BOT_REPO_DIR}/requirements.txt"

# Payment Bot uses its own env file (payment.env), not web.env.
(
    cd "${BOT_REPO_DIR}"
    set -a; source "${PAYMENT_ENV}"; set +a
    .venv/bin/python scripts/check_payment_storage.py --require-postgres
    .venv/bin/python -c "import config"
)

echo "=== [6/9] Inspect revision dan migrasi PostgreSQL ==="
(
    cd "${WEB_REPO_DIR}/backend"
    load_web_environment
    .venv/bin/python -m alembic current
    .venv/bin/python -m alembic heads
    .venv/bin/python -m alembic upgrade head
    .venv/bin/python -m alembic current
    .venv/bin/python -m alembic check
)

echo "=== [7/9] Build frontend production ==="
(
    cd "${WEB_REPO_DIR}/frontend"
    npm ci --prefer-offline
    npm run build
)

echo "=== [8/9] Start/reload seluruh service ==="
node -e "require('${PM2_CONFIG}')"
# Web/API PM2 processes load web.env; Payment Bot PM2 process loads payment.env.
# Subshells isolate each service's environment so secrets do not leak across.
(
    set -a; source "${WEB_ENV}"; set +a
    pm2 startOrReload "${PM2_CONFIG}" \
        --only viralinmas-api,viralinmas-web \
        --update-env
)
(
    set -a; source "${PAYMENT_ENV}"; set +a
    pm2 startOrReload "${PM2_CONFIG}" \
        --only payment-bot \
        --update-env
)
pm2 save

echo "=== [9/9] Health checks ==="
wait_for_api \
    "API health" \
    "http://127.0.0.1:8000/api/v1/health"
wait_for_url \
    "Frontend health" \
    "http://127.0.0.1:3000/"
wait_for_api \
    "Public API health" \
    "https://${PRODUCTION_DOMAIN}/api/v1/health"

[ "$(pm2 pid payment-bot)" != "0" ] \
    || fail "payment-bot tidak berjalan."

pm2 status
echo "DEPLOYMENT: PASS"
