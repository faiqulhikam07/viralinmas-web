#!/usr/bin/env bash
set -e

# ==============================================================================
# Script Otomatis Deploy Production — VIRALINMAS Web
# Dijalankan di VPS Ubuntu setelah upgrade RAM 4GB
# ==============================================================================

REPO_DIR="/root/viralinmas/viralinmas-web"
SHARED_ENV="/root/viralinmas/shared/web.env"

echo "=== [1/6] Navigasi ke direktori project ==="
cd "${REPO_DIR}"

echo "=== [2/6] Menarik update kode terbaru dari GitHub (main) ==="
git fetch origin main
git checkout main
git pull origin main

echo "=== [3/6] Memperbarui dependensi Backend & Database Migrations ==="
cd "${REPO_DIR}/backend"
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# Menjalankan migrasi database Alembic ke PostgreSQL production
echo "Menjalankan migrasi database..."
python -m alembic upgrade head
deactivate

echo "=== [4/6] Membangun Frontend (Next.js Production Build) ==="
cd "${REPO_DIR}/frontend"
npm ci --prefer-offline
npm run build

echo "=== [5/6] Reload PM2 Services ==="
cd "${REPO_DIR}"
pm2 reload deploy/pm2/ecosystem.config.js --only viralinmas-api,viralinmas-web --update-env
pm2 save

echo "=== [6/6] Verifikasi Health Check ==="
sleep 3
HEALTH_STATUS=$(curl -s http://127.0.0.1:8000/api/v1/health || echo "FAILED")
echo "API Health Response: ${HEALTH_STATUS}"

echo ""
echo "=============================================================================="
echo "Deployment berhasil diselesaikan!"
echo "Status PM2:"
pm2 status
echo "=============================================================================="
