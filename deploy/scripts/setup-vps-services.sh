#!/usr/bin/env bash
set -e

# ==============================================================================
# Setup Nginx & SSL untuk domain viralinmas.biz.id di VPS Ubuntu 24.04
# Jalankan script ini di VPS sebagai root atau dengan sudo
# ==============================================================================

DOMAIN="viralinmas.biz.id"
CONF_SOURCE="/root/viralinmas/viralinmas-web/deploy/nginx/viralinmas.biz.id.conf"
CONF_TARGET="/etc/nginx/sites-available/${DOMAIN}.conf"
CONF_LINK="/etc/nginx/sites-enabled/${DOMAIN}.conf"

echo "=== [1/5] Memeriksa instalasi Nginx & Certbot ==="
apt-get update -y
apt-get install -y nginx certbot python3-certbot-nginx

echo "=== [2/5] Menyiapkan direktori ACME challenge ==="
mkdir -p /var/www/certbot

echo "=== [3/5] Memasang konfigurasi Nginx ==="
cp "${CONF_SOURCE}" "${CONF_TARGET}"

if [ ! -f "${CONF_LINK}" ]; then
    ln -s "${CONF_TARGET}" "${CONF_LINK}"
    echo "Symlink ke sites-enabled berhasil dibuat."
fi

# Hapus default nginx site jika masih aktif
if [ -f "/etc/nginx/sites-enabled/default" ]; then
    rm -f "/etc/nginx/sites-enabled/default"
    echo "Default site dinonaktifkan."
fi

echo "=== [4/5] Menguji konfigurasi Nginx ==="
nginx -t

echo "=== [5/5] Reload Nginx ==="
systemctl reload nginx

echo ""
echo "=============================================================================="
echo "Nginx berhasil dikonfigurasi!"
echo "Langkah berikutnya: Jalankan Certbot untuk mendapatkan sertifikat SSL HTTPS:"
echo ""
echo "  certbot --nginx -d ${DOMAIN} -d www.${DOMAIN}"
echo ""
echo "Setelah Certbot berhasil, reload nginx sekali lagi:"
echo "  systemctl reload nginx"
echo "=============================================================================="
