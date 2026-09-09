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
broadcast, blocklist, Telegram action, health Telegram, dan product catalog.

### Payment Bot

Repository `bot-payment` adalah proses Python terpisah. Pada production,
deployment contract mewajibkan storage PostgreSQL dan database URL yang sama
dengan web. Bot menangani Telegram update, payment flow, provisioning/recovery,
blocklist, dan expiry reminders.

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
-> planned job + recipient snapshot
-> OWNER confirmation "SEND"
-> execution_requested_at
-> worker claim
-> Telegram API
-> recipient/job status
```

HTTP 429 dapat dijadwalkan retry. Network timeout dan delivery ambiguity
ditandai gagal tanpa automatic resend.

## Target production topology

```text
Internet
-> Nginx ports 80/443
   -> Next.js 127.0.0.1:3000
   -> FastAPI 127.0.0.1:8000

PM2:
- viralinmas-web
- viralinmas-api
- payment-bot

All application processes -> one PostgreSQL
```

Ini adalah topology yang dikodekan dalam deployment files, bukan pernyataan
bahwa seluruh proses sedang online.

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
