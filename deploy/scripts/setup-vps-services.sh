#!/usr/bin/env bash

set -euo pipefail

DOMAIN="viralinmas.biz.id"
WEB_REPO_DIR="${WEB_REPO_DIR:-/root/viralinmas/viralinmas-web}"
BOOTSTRAP_SOURCE="${WEB_REPO_DIR}/deploy/nginx/${DOMAIN}.bootstrap.conf"
HTTPS_SOURCE="${WEB_REPO_DIR}/deploy/nginx/${DOMAIN}.conf"
RENEWAL_HOOK_SOURCE="${WEB_REPO_DIR}/deploy/scripts/reload-nginx-after-renewal.sh"
CONF_TARGET="/etc/nginx/sites-available/${DOMAIN}.conf"
CONF_LINK="/etc/nginx/sites-enabled/${DOMAIN}.conf"
CERTIFICATE="/etc/letsencrypt/live/${DOMAIN}/fullchain.pem"
PRIVATE_KEY="/etc/letsencrypt/live/${DOMAIN}/privkey.pem"
RENEWAL_HOOK="/etc/letsencrypt/renewal-hooks/deploy/reload-nginx.sh"

certificate_is_ready() {
    [ -f "${CERTIFICATE}" ] \
        && [ -f "${PRIVATE_KEY}" ] \
        && openssl x509 \
            -in "${CERTIFICATE}" \
            -noout \
            -checkend 86400 >/dev/null 2>&1 \
        && openssl x509 \
            -in "${CERTIFICATE}" \
            -noout \
            -checkhost "${DOMAIN}" >/dev/null 2>&1 \
        && openssl x509 \
            -in "${CERTIFICATE}" \
            -noout \
            -checkhost "www.${DOMAIN}" >/dev/null 2>&1
}

active_site_serves_acme() {
    local challenge_directory="/var/www/certbot/.well-known/acme-challenge"
    local challenge_name="viralinmas-setup-$$"
    local challenge_path="${challenge_directory}/${challenge_name}"
    local host
    local response

    nginx -t >/dev/null 2>&1 \
        || return 1
    systemctl enable --now nginx >/dev/null 2>&1 \
        || return 1

    install -d -m 755 \
        "/var/www/certbot/.well-known" \
        "${challenge_directory}"
    install -m 644 /dev/null "${challenge_path}"
    printf '%s' "${challenge_name}" >"${challenge_path}"

    for host in "${DOMAIN}" "www.${DOMAIN}"; do
        if ! response="$(
            curl \
                --fail \
                --max-time 5 \
                --noproxy "*" \
                --silent \
                --show-error \
                --header "Host: ${host}" \
                "http://127.0.0.1/.well-known/acme-challenge/${challenge_name}"
        )"; then
            rm -f "${challenge_path}"
            return 1
        fi

        if [ "${response}" != "${challenge_name}" ]; then
            rm -f "${challenge_path}"
            return 1
        fi
    done

    rm -f "${challenge_path}"
}

activate_http_bootstrap() {
    cp "${BOOTSTRAP_SOURCE}" "${CONF_TARGET}"
    ln -sfn "${CONF_TARGET}" "${CONF_LINK}"
    nginx -t
    systemctl enable --now nginx
    systemctl reload nginx
}

[ "$(id -u)" -eq 0 ] \
    || {
        echo "STOP: Jalankan script sebagai root." >&2
        exit 1
    }

echo "=== [1/6] Install Nginx dan Certbot ==="
apt-get update -y
apt-get install -y nginx certbot curl openssl

echo "=== [2/6] Siapkan ACME challenge ==="
install -d -m 755 /var/www/certbot
rm -f /etc/nginx/sites-enabled/default

if ! certificate_is_ready; then
    [ -n "${CERTBOT_EMAIL:-}" ] \
        || {
            echo "STOP: CERTBOT_EMAIL wajib diisi untuk penerbitan sertifikat." >&2
            exit 1
        }

    if active_site_serves_acme; then
        echo "=== [3/6] Pertahankan HTTPS selama perbaikan sertifikat ==="
    else
        echo "=== [3/6] Aktifkan HTTP bootstrap ==="
        activate_http_bootstrap
    fi

    echo "=== [4/6] Terbitkan sertifikat TLS ==="
    certbot certonly \
        --webroot \
        --webroot-path /var/www/certbot \
        --cert-name "${DOMAIN}" \
        --domain "${DOMAIN}" \
        --domain "www.${DOMAIN}" \
        --email "${CERTBOT_EMAIL}" \
        --agree-tos \
        --non-interactive
else
    echo "=== [3/6] Sertifikat TLS valid sudah tersedia ==="
    echo "=== [4/6] Lewati penerbitan sertifikat ==="
fi

certificate_is_ready \
    || {
        echo "STOP: Sertifikat TLS belum valid untuk ${DOMAIN} dan www.${DOMAIN}." >&2
        exit 1
    }

echo "=== [5/6] Aktifkan HTTPS production ==="
cp "${HTTPS_SOURCE}" "${CONF_TARGET}"
ln -sfn "${CONF_TARGET}" "${CONF_LINK}"
install -m 755 "${RENEWAL_HOOK_SOURCE}" "${RENEWAL_HOOK}"
nginx -t

echo "=== [6/6] Reload Nginx ==="
systemctl enable --now nginx
systemctl reload nginx

echo "NGINX TLS SETUP: PASS"
