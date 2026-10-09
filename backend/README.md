# VIRALINMAS Backend

FastAPI API untuk control plane VIRALINMAS. Baca master overview di
[`../README.md`](../README.md) dan database contract di
[`../docs/architecture/DATABASE.md`](../docs/architecture/DATABASE.md).

## Stack

- Python 3.12
- FastAPI dan Uvicorn
- SQLAlchemy 2 dan PostgreSQL
- Alembic
- Pydantic Settings
- Pytest

## Setup

```bash
cp .env.example .env
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m alembic upgrade head
```

Pada Windows gunakan `.venv\Scripts\python.exe`.

Root Docker Compose menyediakan PostgreSQL development. Jangan mengarahkan
`DATABASE_URL` ke production.

## Run

```bash
.venv/bin/python -m uvicorn app.main:app --reload --port 8000
```

- API: `http://localhost:8000/api/v1`
- Docs development: `http://localhost:8000/docs`
- Health: `http://localhost:8000/api/v1/health`

API docs dimatikan ketika `APP_ENV=production`.

## Commerce manual payment

Checkout QRIS/DANA manual memakai `CommerceOrder` dan `CommercePayment`.
Default-nya tertutup. `COMMERCE_MANUAL_ALLOWED_OFFERS` berisi pasangan
`product_slug:offer_slug` yang benar-benar siap dijual, dipisahkan koma.
Konfigurasi runtime juga harus mengisi instruksi metode yang dipakai;
QRIS memerlukan `COMMERCE_MANUAL_QRIS_IMAGE_URL` HTTPS. Jangan masukkan
nomor/QR pembayaran nyata ke katalog demo atau file repo.

Customer mengunggah satu bukti PNG/JPEG/PDF maksimal 2 MB. OWNER meninjau
queue di `/admin/payments`, mengunduh bukti, dan memberi keputusan dengan
password ulang serta alasan. Hanya approve yang mengubah payment/order ke
`PAID` dan menjalankan materialisasi entitlement yang sama dengan jalur
provider. Reject tidak memberi entitlement. Bukti disimpan privat di DB dan
tidak muncul pada response customer. Migrasi `b82e7f9c41a0` harus dijalankan
pada database disposable saat validasi; migrasi production perlu izin OWNER.

## Validate

```bash
.venv/bin/python -m pytest -q
.venv/bin/python -m alembic check
```

Health HTTP 200 saja belum membuktikan production ready. Periksa payload
application status dan database status.

## Struktur

```text
app/api/v1/       route definitions
app/auth/         session, password, RBAC
app/core/         settings
app/models/       SQLAlchemy models
app/services/     business logic
app/workers/      Telegram/background workers
migrations/       Alembic
scripts/          import, seed, worker, maintenance
tests/            test suite
```
### Global Commerce WEB payment methods (VIR-WEB-010 candidate)

Commerce WEB has a separate global QRIS/DANA manual-method switch, not
`/payment/settings` (that existing route belongs to Payment Bot operations).

- Install the schema migration before using these endpoints. Migration seeds
  both `qris_enabled=false` and `dana_enabled=false`; nothing becomes payable
  merely because code has been deployed.
- Configure the existing `COMMERCE_MANUAL_ALLOWED_OFFERS`,
  `COMMERCE_MANUAL_QRIS_INSTRUCTIONS`,
  `COMMERCE_MANUAL_QRIS_IMAGE_URL` (HTTPS only), and
  `COMMERCE_MANUAL_DANA_INSTRUCTIONS` as appropriate. Do not put secrets in
  source or dashboard payloads.
- OWNER-only `GET/PUT /api/v1/commerce/payment-methods`: independent booleans,
  owner password, confirmation `UBAH`, reason (3–500 chars), and audit.
  The UI is `/admin/payments/settings`.
- Public `GET /api/v1/checkout/manual-methods?product_slug=...&offer_slug=...`
  returns available method names only, without payment instructions.
  `POST /api/v1/checkout/manual` re-checks settings under DB share lock.
- All WEB offers share these settings. Existing real-offer allowlist is still
  required; demo offers remain blocked. A method switched OFF blocks **new**
  checkout only; existing order/status/proof/review still uses the original
  canonical payment workflow.
- No PG provider is activated, and Telegram Bot payment configuration remains
  completely separate.

This section documents the source candidate; it does not assert migration,
deployment, or production availability.
