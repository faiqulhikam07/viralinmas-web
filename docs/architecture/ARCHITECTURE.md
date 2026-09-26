# Architecture

## Komponen

### Frontend

- Next.js 15 App Router, React 19, dan TypeScript.
- Route dashboard berada di `frontend/app/`.
- API client berada di `frontend/lib/`.
- Production build menggunakan `NEXT_PUBLIC_API_BASE_URL=/api/v1` agar request
  melewati reverse proxy domain yang sama.
- Repository tidak memakai Tailwind CSS; style utama berada di
  `frontend/app/globals.css`.

### Backend

- FastAPI dengan prefix default `/api/v1`.
- SQLAlchemy models dan services menggunakan PostgreSQL.
- Alembic mengelola schema.
- API docs hanya aktif jika `APP_ENV` bukan `production`.
- CORS hanya mengizinkan `FRONTEND_ORIGIN` yang dikonfigurasi.

Domain API meliputi health, auth, admin, audit, bots, dashboard, analytics,
payment, package, membership, personal link, settings, channel, VCS, support,
broadcast, blocklist, Telegram action, health Telegram, product catalog, dan
customer-owned source delivery entitlement.

### Payment Bot

Repository `payment-bot` adalah proses Python terpisah. Pada production,
deployment contract mewajibkan storage PostgreSQL dan database URL yang sama
dengan web. Bot menangani Telegram update, payment flow, provisioning/recovery,
blocklist, dan expiry reminders.

Status lokal (`main @ 2dc8f44`): Web ↔ Payment Bot LOCAL INTEGRATION DONE.
Parity terverifikasi: promo quota, package lifecycle guards, multi-package
rejoin, VIP shared-table, blocklist. Shared authority audit PASS:
satu baris kanonis `payment_settings`; `payment_bot_admins` adalah baris
bersama Bot-admin / Web-Talent; `payment_vs_configs` adalah konfigurasi
bersama; dual UI bukan double source of truth. `PAYMENT_STORAGE_BACKEND`
production UNVERIFIED di batch ini (.env tidak dibaca); jika production
memakai `sqlite`, halaman manajemen Web tidak mengendalikan runtime Bot.

### Workers

- `telegram_action` dan membership workers memproses tindakan Telegram yang
  diantrekan melalui database.
- Broadcast worker hanya mengambil job yang telah di-dispatch.
- Expiry notification loop berjalan di proses bot dan memakai persistent claim.

### Database

PostgreSQL adalah source of truth production. SQLite masih didukung bot untuk
local/legacy compatibility, tetapi tidak memenuhi production deployment
contract saat ini.

## Data flow

### Payment dan membership

```text
Telegram user
-> Payment Bot
-> PostgreSQL transaction/package/user
-> approval atau operation
-> entitlement + invite/action state
-> Telegram membership provisioning
```

Web mengelola state yang sama melalui FastAPI. Relasi legacy tidak semuanya
memakai database foreign key; service dan migration harus diperiksa sebelum
mengasumsikan referential cascade.

### Entitlement dan expiry

Payment Bot/VIP entitlement flow di bawah berbeda dari commerce source
delivery. Kontrak COM-011 ada di
[`SOURCE_DELIVERY_ENTITLEMENT.md`](SOURCE_DELIVERY_ENTITLEMENT.md).

```text
vip_packages.duration_days
-> grant/renew entitlement
-> vip_entitlements.expires_at
-> expiry_notifications H-3/H-1
-> Payment Bot send_message
```

Web active-access contract:

```sql
status = 'active'
AND (expires_at IS NULL OR expires_at > current time)
```

Reminder claim unik untuk entitlement, reminder day, dan expiry snapshot.

### Broadcast

```text
template
-> select user audience OR strict-green channel/group targets
-> backend re-verification + planned job + immutable recipient snapshot
-> OWNER confirmation "SEND"
-> execution_requested_at
-> worker claim
-> live blocklist check (user) OR strict-green re-verification (chat)
-> Telegram API
-> recipient/job status
```

HTTP 429 dapat dijadwalkan retry. Network timeout dan delivery ambiguity
ditandai gagal tanpa automatic resend.

Discovery channel/group membaca registry existing (`payment_channels` dan mapping
`vip_packages`) sebagai sumber kandidat, bukan bukti kelayakan. Satu predicate
backend dipakai discovery, planning, dan worker. Planning bersifat atomic: satu
target yang tidak eligible menggagalkan seluruh job tanpa recipient parsial dan
tanpa send. Worker memverifikasi ulang sebelum setiap attempt, termasuk setelah
backoff 429. Recipient chat dan user memakai sender snapshot yang sama.

## Target production topology

```text
Internet
-> Netlify (storefront)  : viralinmas.biz.id
-> VPS Nginx (api)       : api.viralinmas.biz.id -> FastAPI 127.0.0.1:8000

PM2 (current Web VPS):
- viralinmas-api (FastAPI, 2 workers)
- viralinmas-login-bot (customer Telegram auth transport)

External / separate repos:
- payment-bot (separate repo/runtime)
- 9router (separate repo/runtime)

All processes -> shared PostgreSQL
```

Ini adalah topology yang dikodekan dalam deployment files (`deploy/...`), bukan pernyataan bahwa seluruh proses sedang online. Legacy full-VPS topology (`viralinmas-web` PM2 Next.js :3000) dihentikan; lihat `docs/architecture/PUBLIC_COMMERCE_SPLIT.md` dan `deploy/README.md`.

## Boundaries

- Development: PostgreSQL Docker lokal, Telegram live execution off.
- Staging: support ada pada configuration gates dan smoke tooling, tetapi
  environment staging permanen saat ini `UNKNOWN`.
- Production: shared restricted environment file, one database, Nginx/TLS,
  PM2, backup sebelum migration, dan human execution.

## Source references

- Models dan migrations: `backend/app/models/`, `backend/migrations/`.
- API routing: `backend/app/api/v1/router.py`.
- Frontend routes: `frontend/app/`.
- PM2: `deploy/pm2/ecosystem.config.js`.
- Deployment: `deploy/scripts/` dan `deploy/nginx/`.
