# VIRALINMAS Current Infrastructure

**Status:** Canonical non-secret topology
**Updated:** 2026-09-15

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

Repository mempunyai deployment target
`/root/viralinmas/viralinmas-web`, tetapi runtime Web/API/frontend yang sedang
aktif di SumoPod belum dibuktikan dalam normalisasi dokumentasi ini.

**Status: UNVERIFIED.** Verifikasi terpisah diperlukan sebelum runbook deploy
berikutnya dipakai.

## 9Router

| Item | Current context | Evidence |
|---|---|---|
| PM2 process | `9router` | OWNER-PROVIDED |
| Data path | `/root/.9router` | OWNER-PROVIDED |
| Bind | `127.0.0.1:20128` | OWNER-PROVIDED |
| Last verified version | `0.5.75` | OWNER-PROVIDED; current live version UNVERIFIED |
| Combo authority | Exact provider/model routing hanya di `docs/tools-owner/AI_OPERATING_RULES.md`; tidak diduplikasi di sini | REPOSITORY |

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
- Environment files are service-separated: `shared/web.env` untuk Web/API
  runtime dan `shared/payment.env` untuk Payment Bot runtime. Keduanya dapat
  merujuk ke `DATABASE_URL` PostgreSQL yang sama. Template ada di
  `deploy/production-web.env.example` dan
  `deploy/production-payment.env.example`. Deploy script (`deploy-production.sh`)
  memuat `web.env` untuk Web/API steps dan `payment.env` untuk Payment Bot steps.
- Database restore, credential rotation, dan destructive action memerlukan
  backup, rollback plan, serta approval ekspisit.
