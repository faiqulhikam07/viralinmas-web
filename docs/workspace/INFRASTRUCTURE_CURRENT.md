> **PERINGATAN (16 Oktober 2026):** nama `INFRASTRUCTURE_CURRENT` adalah label historis yang menyesatkan. Dokumentasi di bawah adalah snapshot lama, **bukan** deskripsi VPS live. Audit OWNER terbaru ada pada `faiqulhikam07/viralinmas-ops/docs/OPERATIONS.md`: host Ubuntu 24.04.4, production/staging `/srv/viralinmas`, OPS staging aktif, PostgreSQL 16, 9Router di `/srv/viralinmas/data/9router`. Jangan menjalankan path/perintah lama tanpa validasi. File dipertahankan sementara sebagai referensi, bukan dihapus tanpa audit.

# VIRALINMAS Current Infrastructure

**Status:** Canonical non-secret topology
**Updated:** 2026-09-24

Dokumen ini hanya menyimpan path, process, service, dan boundary non-secret.
Password, token, private key, provider credential, private Telegram identifier,
invite link, dan recovery material tidak boleh ditulis di sini.

## Evidence labels

- **OWNER-PROVIDED:** context terbaru dari owner; belum otomatis live-verified.
- **REPOSITORY:** dibuktikan oleh file/config Git lokal.
- **VERIFIED:** diverifikasi langsung pada environment yang disebutkan.
- **UNVERIFIED:** belum ada evidence langsung pada checkpoint ini.

## Production VPS

| Item | Current context | Evidence |
|---|---|---|
| Provider | SumoPod | OWNER-PROVIDED |
| Public address | Owner-private; not stored in repository docs | Redacted |
| Process manager | PM2 | OWNER-PROVIDED |
| Reverse proxy | Nginx | OWNER-PROVIDED |
| Database service | PostgreSQL 16 | OWNER-PROVIDED |

Old Domainesia VPS berstatus **DECOMMISSIONED**. Environment tersebut bukan
production dan bukan rollback aktif.

## Payment production

| Item | Current context | Evidence |
|---|---|---|
| Runtime path | `/root/viralinmas/payment-bot` | OWNER-PROVIDED |
| Environment path | `/root/viralinmas/shared/payment.env` | OWNER-PROVIDED |
| Database | `viralinmas_prod` | OWNER-PROVIDED |
| Application process | `payment-bot` | OWNER-PROVIDED |

Environment file hanya boleh dibaca/dikelola oleh operator yang berwenang pada
VPS. Nilainya tidak disalin ke Git, chat, warnet, atau dokumentasi.

## Web production

| Item | Current context | Evidence |
|---|---|---|
| Code baseline | `main @ 0769c2f` | OWNER-PROVIDED |
| Database migration | `c4a91f2e7b60` | OWNER-PROVIDED |
| Public storefront | `viralinmas.biz.id` on Netlify | OWNER-PROVIDED |
| Public API | `api.viralinmas.biz.id` → VPS Nginx → FastAPI `127.0.0.1:8000` | OWNER-PROVIDED |
| API process | `viralinmas-api` | OWNER-PROVIDED |
| Customer login process | `viralinmas-login-bot` using `scripts/run_customer_login_bot.py` | OWNER-PROVIDED |

Customer login production runtime is operational. The public frontend reads
the bot handle from `NEXT_PUBLIC_CUSTOMER_LOGIN_BOT_USERNAME`; no handle,
token, proof key, or secret value is stored here. DOKU sandbox create and its
staging checkout are reachable with QRIS and e-wallet visible, but a real
`SUCCESS` → webhook → canonical `PAID` transition remains unverified.

## 9Router

| Item | Current context | Evidence |
|---|---|---|
| PM2 process | `9router` | OWNER-PROVIDED |
| Data path | `/root/.9router` | OWNER-PROVIDED |
| Bind | `127.0.0.1:20128` | OWNER-PROVIDED |
| Last verified version | `0.5.75` | OWNER-PROVIDED; current live version UNVERIFIED |
| Executor/provider routing | Exact provider/model/combo adalah runtime/tooling state; verifikasi live saat diperlukan. Owner Handbook hanya menjelaskan workflow, bukan daftar model permanen. | VERIFY-FIRST |

9Router adalah model gateway, bukan agent dan bukan source of truth.

Client Windows/warnet menggunakan topology:

```text
Windows / warnet
-> SSH tunnel atau private path
-> SumoPod
-> 127.0.0.1:20128
-> 9Router
```

Jangan expose bind ke public interface. Root SSH tidak boleh menjadi daily
dashboard credential pada public PC. Restricted tunnel user masih
**PLANNED / UNVERIFIED** dan harus diverifikasi pada task infrastructure
terpisah.

`C:\dev-vir\RUN-9ROUTER.cmd` adalah helper local fallback/historical. Ia bukan
bukti bahwa gateway utama masih berjalan lokal.

## Telegram operations policy

- Existing bots, usernames, dan tokens dipertahankan selama recovery/account
  ownership masih diproses.
- Jangan membuat replacement bot, mengganti username, atau revoke token hanya
  karena account operator sementara tidak dapat diakses.
- Application authorization memakai multiple owner/admin IDs dari
  environment/config.
- Bot platform ownership, application owner/admin, dan channel/group ownership
  adalah tiga boundary berbeda.
- Channel/group target berasal dari config; jangan hardcode private identifier.
- Media dan Menfess belum dipindahkan/diaktifkan sebagai production runtime baru
  pada checkpoint ini.

## Deployment boundary

- Production access memerlukan instruksi owner untuk exact task.
- Preflight dan backup dilakukan sebelum migration/deploy berisiko.
- Live status tidak boleh disimpulkan dari source atau PM2 config.
- Environment files are service-separated: `shared/web.env` untuk FastAPI dan
  dedicated Customer Login Bot runtime, sedangkan `shared/payment.env` untuk
  Payment Bot runtime. Keduanya dapat
  merujuk ke `DATABASE_URL` PostgreSQL yang sama. Template ada di
  `deploy/production-web.env.example` dan
  `deploy/production-payment.env.example`. Current Web deploy script
  (`deploy-production.sh`) hanya memuat `web.env` dan mengelola API/Login Bot
  pada VPS. Ia tidak memuat `payment.env`, menyentuh Payment Bot/9Router, atau
  build/reload storefront Netlify maupun legacy PM2 frontend.
- Database restore, credential rotation, dan destructive action memerlukan
  backup, rollback plan, serta approval ekspisit.
