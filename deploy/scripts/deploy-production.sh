#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "${SCRIPT_DIR}/production-common.sh"

BACKUP_DIR="${BACKUP_DIR:-${VIRALINMAS_ROOT}/backups/postgres}"
PM2_CONFIG="${WEB_REPO_DIR}/deploy/pm2/ecosystem.config.js"

[ "$(id -u)" -eq 0 ] \
    || fail "Jalankan deployment sebagai root."

update_web_repository() {
    local worktree_status

    worktree_status="$(
        git -C "${WEB_REPO_DIR}" status \
            --porcelain \
            --untracked-files=all
    )"

    if [ -n "${worktree_status}" ]; then
        fail "Ada perubahan yang belum disimpan di ${WEB_REPO_DIR}."
    fi

    git -C "${WEB_REPO_DIR}" fetch origin main
    git -C "${WEB_REPO_DIR}" checkout main
    git -C "${WEB_REPO_DIR}" pull --ff-only origin main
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

echo "=== [1/7] Web split production preflight ==="
"${SCRIPT_DIR}/preflight-production.sh"
# Preflight runs in a child process. Load the validated Web environment again
# in this shell so the backup step can use PRODUCTION_POSTGRES_URL safely.
load_web_environment
validate_web_environment

echo "=== [2/7] Backup PostgreSQL sebelum release code ==="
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

echo "=== [3/7] Update source Web ==="
update_web_repository

echo "=== [4/7] Install dependensi backend ==="
if [ ! -x "${WEB_REPO_DIR}/backend/.venv/bin/python" ]; then
    python3.12 -m venv "${WEB_REPO_DIR}/backend/.venv"
fi

"${WEB_REPO_DIR}/backend/.venv/bin/python" -m pip install \
    --requirement "${WEB_REPO_DIR}/backend/requirements.txt"

echo "=== [5/7] Inspect revision dan migrasi PostgreSQL ==="
(
    cd "${WEB_REPO_DIR}/backend"
    load_web_environment
    .venv/bin/python -m alembic current
    .venv/bin/python -m alembic heads
    .venv/bin/python -m alembic upgrade head
    .venv/bin/python -m alembic current
    .venv/bin/python -m alembic check
)

echo "=== [6/7] Start/reload Web VPS services ==="
node -e "require('${PM2_CONFIG}')"
# The Netlify storefront is an external deployment target. This VPS workflow
# manages only FastAPI and the dedicated Customer Login Bot with web.env.
(
    set -a
    # shellcheck source=/dev/null
    source "${WEB_ENV}"
    set +a
    pm2 startOrReload "${PM2_CONFIG}" \
        --only viralinmas-api,viralinmas-login-bot \
        --update-env
)

echo "=== [7/7] Health checks ==="
wait_for_api \
    "API health" \
    "http://127.0.0.1:8000/api/v1/health"
wait_for_api \
    "Public API health" \
    "https://${API_DOMAIN}/api/v1/health"

[ "$(pm2 pid viralinmas-api)" != "0" ] \
    || fail "viralinmas-api tidak berjalan."
[ "$(pm2 pid viralinmas-login-bot)" != "0" ] \
    || fail "viralinmas-login-bot tidak berjalan."

pm2 describe viralinmas-api >/dev/null
pm2 describe viralinmas-login-bot >/dev/null
echo "WEB SPLIT DEPLOYMENT: PASS"