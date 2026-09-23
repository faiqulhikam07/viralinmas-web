#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "${SCRIPT_DIR}/production-common.sh"

for command_name in \
    curl \
    git \
    node \
    npm \
    pg_dump \
    pm2 \
    psql \
    python3.12
do
    require_command "${command_name}"
done

require_directory "${WEB_REPO_DIR}/.git"
require_directory "${BOT_REPO_DIR}/.git"

if [ "${SKIP_VPS_MEMORY_CHECK:-false}" != "true" ]; then
    memory_kib="$(awk '/^MemTotal:/ {print $2}' /proc/meminfo)"

    [ "${memory_kib}" -ge 3670016 ] \
        || fail "VPS minimal membutuhkan sekitar 4GB RAM."
fi

load_web_environment
validate_web_environment
load_payment_environment
validate_payment_environment

PGCONNECT_TIMEOUT=5 psql "${PRODUCTION_POSTGRES_URL}" \
    --no-password \
    --tuples-only \
    --command "SELECT 1" \
    | grep -q 1 \
    || fail "Koneksi PostgreSQL production gagal."

echo "PRODUCTION PREFLIGHT: PASS"
