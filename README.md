# VIRALINMAS Web

Control plane internal untuk operasional Payment Bot dan membership Telegram
VIRALINMAS. Repository ini berisi FastAPI API, dashboard Next.js, migrasi
PostgreSQL, worker Telegram, serta tooling deployment untuk web dan
`payment-bot`.

`README.md` adalah peta utama. Detail yang mudah berubah berada di `docs/`,
sedangkan runbook production berada dekat script-nya di `deploy/README.md`.

## AI Development Stack

- **GPT Chat**: technical lead dan source of truth; menentukan scope, risiko,
  executor, model, acceptance criteria, serta review hasil.
- **Kilo + 9Router**: primary local coding executor untuk batch backend,
  frontend, test, dan refactor yang sudah dibatasi scope-nya.
- **GitHub Copilot**: light/mechanical executor untuk docs, CSS, wiring,
  rename, dan perubahan berisiko rendah.
- **ChatGPT Work**: special heavy executor bila GPT Chat menilai audit,
  architecture, payment, security, concurrency, atau multi-service memang
  membutuhkan autonomous execution lebih besar.
- **Owner**: satu-satunya pemegang keputusan commit, push, merge, deploy,
  production, dan secrets.

Detail policy executor, model terverifikasi, setup harian, dan SOP PC baru:
[`docs/tools-owner/TOOLS_OWNER.md`](docs/tools-owner/TOOLS_OWNER.md) dan
[`docs/tools-owner/VIRALINMAS_AI_OPERATING_RULES.md`](docs/tools-owner/VIRALINMAS_AI_OPERATING_RULES.md).

## Status saat ini

| Area | Status terverifikasi dari repository |
|---|---|
| Backend API dan migrasi | Implemented |
| Frontend control plane | Implemented |
| Payment, package, membership, support, dan blocklist | Implemented |
| Broadcast dengan explicit dispatch gate | Implemented |
| Telegram action dan membership workers | Implemented |
| Durasi paket, entitlement expiry, dan reminder H-3/H-1 | Implemented |
| Deployment production web + bot | Script dan preflight tersedia |
| Status runtime production saat ini | UNKNOWN — tidak dapat ditentukan dari Git |
| Task aktif | Payment Bot -> Web management parity; lihat `docs/project/MIGRATION_PARITY.md` |

Jangan memakai jumlah test atau status VPS dari dokumen lama sebagai fakta
permanen. Verifikasi ulang melalui CI, command lokal, dan server saat diperlukan.


## Master PRD: Payment Bot -> Web

Repository ini adalah target **management/control plane** untuk `payment-bot`. Payment Bot tetap menjadi Telegram runtime customer; website mengambil alih pekerjaan owner/admin secara bertahap melalui FastAPI, PostgreSQL, dan Telegram outbox/worker.

Source of truth:
1. keputusan terbaru owner;
2. [`docs/prd/VIRALINMAS_MASTER_PRD.md`](docs/prd/VIRALINMAS_MASTER_PRD.md) = arah produk utama;
3. [`docs/prd/VIRALINMAS_MASTER_CHECKLIST.md`](docs/prd/VIRALINMAS_MASTER_CHECKLIST.md) = status implementasi dan batch;
4. [`docs/project/CURRENT_TASK.md`](docs/project/CURRENT_TASK.md) = fokus kerja aktif;
5. [`docs/project/DECISIONS.md`](docs/project/DECISIONS.md) = keputusan teknis/produk penting;
6. [`docs/project/MIGRATION_PARITY.md`](docs/project/MIGRATION_PARITY.md) = matriks parity Payment Bot;
7. dokumentasi teknis terkait;
8. source code dan automated test = fakta implementasi aktual;
9. `docs/archive/` = historical reference, bukan source of truth aktif.

Urutan roadmap aktif:
1. P0 repository/data migration hygiene + PostgreSQL rehearsal.
2. P1 Payment Bot owner-panel parity: settings/caption, Talent, transaction decision control-plane (Batch 1), transaction worker/finalizer (Batch 2 LOCAL PASS; staging/E2E pending), recovery/staging harness, promo, manual claim, support, rejoin.
3. Marketplace/payment-gateway/customer-portal/multi-bot **HOLD** sampai P1 cukup.

### Authentication

Selama development, login username + password dummy diperbolehkan. Gunakan `DEV_OWNER_USERNAME`/`DEV_OWNER_PASSWORD`; jangan hardcode password aktual ke source. Production target adalah **OWNER login by email + password + email verification**. Penambahan ADMIN menjadi pending dan memerlukan approval/verifikasi OWNER via email. Detail keamanan dan arah authentication aktif: [`docs/architecture/SECURITY.md`](docs/architecture/SECURITY.md) dan Master PRD.

## Arsitektur singkat

```text
Browser
  -> Nginx/TLS
     -> Next.js :3000
     -> FastAPI :8000
                    \
Payment Bot --------> PostgreSQL
Telegram workers ----/
  -> Telegram Bot API
```

Production dirancang menggunakan satu PostgreSQL yang sama untuk web dan bot.
Frontend production memakai API same-origin `/api/v1`. Detail:
[`docs/architecture/ARCHITECTURE.md`](docs/architecture/ARCHITECTURE.md).

## Technology stack

- Backend: Python 3.12, FastAPI, SQLAlchemy 2, Alembic, Pydantic Settings.
- Frontend: Next.js 15, React 19, TypeScript, ESLint.
- Database: PostgreSQL; Docker Compose memakai PostgreSQL 16 untuk development.
- Bot: repository terpisah
  [`faiqulhikam07/payment-bot`](https://github.com/faiqulhikam07/payment-bot),
  Python dan `python-telegram-bot` 20.7.
- Production target: Nginx, PM2, Certbot, PostgreSQL client, domain
  `viralinmas.biz.id`.

## Fitur implemented

- Login admin dengan session cookie, role `OWNER`/`ADMIN`, dan audit log.
- Dashboard, analytics, bot registry/heartbeat, admin management, dan blocklist.
- Pengelolaan user, transaksi, paket, payment settings, VS configuration,
  support read, personal invite link, dan membership; channel management masih
  diselesaikan bertahap sesuai Master Checklist.
- Product catalog dan offer/plan metadata.
- Telegram action outbox serta worker membership.
- Broadcast template/job, snapshot recipient, explicit confirmation `"SEND"`,
  rate-limit retry, dan perlindungan ambiguous delivery.
- Paket berdurasi 1–3650 hari atau lifetime, entitlement expiry, dan reminder
  H-3/H-1 yang disimpan secara idempotent.
- Deployment preflight, PostgreSQL backup sebelum migrasi, Nginx/TLS setup,
  PM2 restart, dan operational health verification.

## In progress dan planned

- Full PostgreSQL migration rehearsal masih perlu database development/staging yang nyata.
- Transaction approve/reject **Batch 2 worker/finalizer sudah LOCAL PASS: implemented, 18 targeted tests + 54 related regression tests lulus, dan local safety smoke lulus; staging/E2E masih pending**. Development tetap non-live; production execution default off dan belum dimasukkan ke PM2 sampai PostgreSQL/staging rehearsal selesai. Detail: [`docs/audits/BATCH_02_TRANSACTION_WORKER_AUDIT.md`](docs/audits/BATCH_02_TRANSACTION_WORKER_AUDIT.md).
- Transaction recovery **B03A/B sudah selesai; B03C+D DONE / LOCAL PASS (automated)** pada commit `d8f6383`: OWNER API `POST /api/v1/telegram-actions/{action_id}/transaction-recovery`, confirmation `RECOVER`, recovery + audit atomik, dan finalisasi `DELIVERED` tanpa resend. Verifikasi 2026-09-10: 47 API tests baru; 139 total related tests passed, 3 warnings. Detail: [`audit B03C+D`](docs/audits/BATCH_03CD_TRANSACTION_RECOVERY_AUDIT.md).
- **B03E DONE / LOCAL PASS** pada commit `fcc4b2e`: disposable PostgreSQL membuktikan JSONB, SKIP LOCKED, retry cap, recovery safety, dan recovery liveness; 9 PG tests + 93 related regression passed merupakan evidence historical. B03C+D dan B03E sudah tercakup dalam referensi `origin/main`. Detail: [`audit B03E`](docs/audits/BATCH_03E_POSTGRES_RECOVERY_AUDIT.md).
- **Fresh-PC local setup LOCAL PASS**, dikonfirmasi owner 2026-09-11: PostgreSQL lokal dan `viralinmas_dev` tersedia, Alembic upgrade head serta seed DEV owner berhasil, backend/frontend berjalan, dan DEV login berhasil.
- **B03F readiness audit selesai**; 97 automated tests non-live passed, 3 warnings. Berikutnya implementasi Telegram Staging / Non-Production E2E di dalam B03: worker transaksi saat ini hanya menerima production, sehingga perlu jalur staging dan isolasi target sebelum eksekusi. Telegram staging, production verification, dan production enablement tetap **BELUM**; B04 belum dimulai. Detail: [`audit B03F`](docs/audits/BATCH_03F_TELEGRAM_STAGING_READINESS_AUDIT.md).
- Promo, manual sale/claim action, support actions, dan rejoin masih berada di backlog parity.
- Marketplace, payment gateway publik, customer portal, dan multi-bot tetap HOLD.

## Struktur penting

```text
backend/
  app/api/v1/       REST API
  app/models/       SQLAlchemy models dan contract penting
  app/services/     business logic
  migrations/       Alembic migrations
  scripts/          import, seed, worker, dan maintenance
  tests/            backend tests
frontend/
  app/              Next.js routes
  components/       shared UI
  lib/              API clients dan types
deploy/
  nginx/            HTTP bootstrap dan HTTPS config
  pm2/              process definitions
  scripts/          preflight, setup, dan deployment
docs/               dokumentasi project
scripts/            helper development PowerShell
```

## Quick start

Prasyarat: Git, Python 3.12, Node.js/npm, dan PostgreSQL lokal.
Docker diperlukan hanya untuk jalur Docker Compose atau batch khusus container.
Panduan fresh-PC yang sudah tervalidasi: [`START_HERE`](docs/tools-owner/START_HERE.md).

### Windows PowerShell

```powershell
git clone https://github.com/faiqulhikam07/viralinmas-web.git
Set-Location viralinmas-web
.\scripts\setup-dev.ps1
```

### Manual, lintas platform

```bash
git clone https://github.com/faiqulhikam07/viralinmas-web.git
cd viralinmas-web
cp .env.example .env
cp backend/.env.example backend/.env
cp frontend/.env.local.example frontend/.env.local
docker compose up -d postgres
python3.12 -m venv backend/.venv
backend/.venv/bin/python -m pip install -r backend/requirements.txt
(cd frontend && npm ci)
(cd backend && .venv/bin/python -m alembic upgrade head)
```

Pada Windows, gunakan `backend\.venv\Scripts\python.exe` sebagai pengganti
`backend/.venv/bin/python`.

Jalankan pada terminal terpisah:

```bash
cd backend
.venv/bin/python -m uvicorn app.main:app --reload --port 8000
```

```bash
cd frontend
npm run dev
```

Endpoint development:

- Dashboard: `http://localhost:3000`
- API docs: `http://localhost:8000/docs`
- Health: `http://localhost:8000/api/v1/health`

Panduan komputer baru dan cleanup credential:
[`docs/tools-owner/START_HERE.md`](docs/tools-owner/START_HERE.md).

## Environment variables

Jangan menyalin nilai production ke dokumentasi atau komputer umum.

| Scope | Template | Kelompok variable |
|---|---|---|
| PostgreSQL development | `.env.example` | `POSTGRES_*` |
| FastAPI development | `backend/.env.example` | app, database, CORS, Telegram execution gates |
| Next.js development | `frontend/.env.local.example` | `NEXT_PUBLIC_API_BASE_URL` |
| Production web + bot | `deploy/production.env.example` | database bersama, bot, Telegram, expiry, blocklist |

Daftar dan aturan lengkap: [`docs/architecture/SECURITY.md`](docs/architecture/SECURITY.md) dan
[`docs/architecture/DEPLOYMENT.md`](docs/architecture/DEPLOYMENT.md).

## Validation

```bash
cd backend
.venv/bin/python -m pytest -q
.venv/bin/python -m alembic check
```

```bash
cd frontend
npm run lint
npm run build
```

CI juga memvalidasi script deployment dan konfigurasi Nginx. Gunakan test
terfokus selama iterasi, lalu jalankan suite area terdampak sebelum merge.

## Security dan important rules

1. Jangan commit `.env`, token, password, private key, database dump, atau data
   user hasil recovery.
2. Development tidak boleh terhubung ke database production.
3. Jangan aktifkan Telegram live execution hanya untuk menguji perubahan.
4. Broadcast `planned` tidak boleh dikirim tanpa explicit dispatch.
5. Production deployment memerlukan persetujuan dan eksekusi manusia.
6. Jangan menjalankan Git destruktif atau menimpa perubahan lokal.
7. Untuk AI agent, baca [`AGENTS.md`](AGENTS.md) sebelum mengubah file.

## Git dan AI workflow

```text
inspect Git + docs
-> pilih scope kecil
-> edit
-> test/lint/build yang relevan
-> review diff dan secret exposure
-> update docs yang terdampak
-> commit/push hanya jika diminta
-> tulis handoff
```

Branch `main` adalah branch utama. Jangan menganggap nama branch lama sebagai
kebijakan permanen; ikuti instruksi owner dan kondisi remote saat task dimulai.
Saat berpindah sesi atau AI, gunakan repository, Master PRD, Master Checklist,
`CURRENT_TASK.md`, `DECISIONS.md`, dan Git history sebagai continuity layer.

## Documentation map

| Dokumen | Fungsi |
|---|---|
| [`AGENTS.md`](AGENTS.md) | Aturan universal developer dan AI agent |
| [`docs/tools-owner/START_HERE.md`](docs/tools-owner/START_HERE.md) | Setup komputer baru dan workspace sementara |
| [`docs/architecture/ARCHITECTURE.md`](docs/architecture/ARCHITECTURE.md) | Komponen dan data flow aktual |
| [`docs/architecture/DATABASE.md`](docs/architecture/DATABASE.md) | Tabel, relasi logis, migration, constraints |
| [`docs/design/DESIGN.md`](docs/design/DESIGN.md) | Pola UI yang sudah digunakan |
| [`docs/architecture/SECURITY.md`](docs/architecture/SECURITY.md) | Auth, authorization, secret, production safety |
| [`docs/architecture/DEPLOYMENT.md`](docs/architecture/DEPLOYMENT.md) | Batas deployment dan link ke runbook |
| [`deploy/README.md`](deploy/README.md) | Runbook production yang executable |
| [`docs/project/CURRENT_TASK.md`](docs/project/CURRENT_TASK.md) | Checkpoint pekerjaan aktif |
| [`docs/prd/VIRALINMAS_MASTER_PRD.md`](docs/prd/VIRALINMAS_MASTER_PRD.md) | Arah produk utama |
| [`docs/prd/VIRALINMAS_MASTER_CHECKLIST.md`](docs/prd/VIRALINMAS_MASTER_CHECKLIST.md) | Status implementasi dan batch |
| [`docs/project/MIGRATION_PARITY.md`](docs/project/MIGRATION_PARITY.md) | Matriks parity Payment Bot |
| [`docs/project/DECISIONS.md`](docs/project/DECISIONS.md) | Keputusan teknis/produk terverifikasi |

## Troubleshooting

- Health HTTP 200 belum tentu siap; pastikan payload menyatakan environment
  production, status aplikasi `ok`, dan database `ok`.
- Error autentikasi database: cocokkan `.env` development dengan nilai Docker
  Compose, lalu cek `docker compose ps postgres`.
- Frontend gagal memanggil API: development memakai URL backend lokal;
  production wajib `/api/v1`.
- Alembic tidak menemukan konfigurasi: jalankan dari folder `backend/`.
- Bot production gagal preflight: ketiga database URL harus menunjuk PostgreSQL
  yang sama dan storage backend harus `postgres`.
- Script deployment berhenti pada worktree: commit/stash secara aman atau
  selesaikan file yang belum dilacak; script sengaja menolak checkout kotor.


## Development Workflow

VIRALINMAS dikembangkan dengan pendekatan incremental dan batch-based.

Owner adalah solo junior developer, sehingga setiap perubahan harus:
- memiliki scope yang jelas;
- mudah direview;
- aman untuk dicopy-paste;
- tidak mengubah area unrelated;
- mempunyai checkpoint sebelum batch berikutnya.

Default scope satu batch:
- satu feature slice; atau
- sekitar 2?5 file yang saling terkait.

Patch besar diperbolehkan jika scope tetap jelas, koheren, dan dapat diuji sebagai satu batch.

### Change Instructions

Setiap perubahan harus menjelaskan:
1. file/path yang diubah;
2. apakah kode ditambah, diganti, atau dihapus;
3. lokasi perubahan;
4. command yang harus dijalankan;
5. hasil yang diharapkan;
6. test/check yang wajib dilakukan.

Untuk Windows, command owner-facing harus PowerShell dan siap copy-paste.

### Validation Gate

Sebelum batch dianggap selesai:
1. jalankan test relevan;
2. jalankan `git diff --check`;
3. review `git status`;
4. review diff perubahan;
5. pastikan tidak ada secret/env/token ikut berubah;
6. commit hanya setelah checkpoint;
7. push setelah owner menyetujui.

Jangan menyatakan sebuah batch DONE hanya karena kodenya sudah ditulis.

Bedakan status:
- CODED
- AUTOMATED TESTED
- LOCAL PASS
- STAGING PASS
- PRODUCTION VERIFIED

### Git Rules

- Jangan gunakan `git add .`.
- Stage file secara spesifik.
- Jangan melakukan destructive Git command tanpa persetujuan owner.
- Jangan commit `.env`, token, password, private key, database dump, atau secret lain.
- Commit/push dilakukan setelah test dan checkpoint.

### Safety Rules

- Jangan menyentuh production tanpa approval owner.
- Jangan memakai database production untuk development/test.
- Jangan mengaktifkan Telegram live execution hanya untuk testing.
- Jangan rewrite area besar yang tidak terkait.
- Jangan mengganti arsitektur yang sudah disetujui tanpa review.

### Batch Reporting

Setelah setiap batch selalu laporkan:

**SUDAH**
- pekerjaan yang sudah selesai beserta level verifikasinya.

**PROSES**
- pekerjaan/batch yang sedang aktif.

**BELUM**
- pekerjaan yang belum dimulai atau masih menunggu test/staging/production.
