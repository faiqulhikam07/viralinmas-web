# Public Commerce Split Deployment

## Status

**DEPLOYED — OWNER-PROVIDED PRODUCTION STATE (2026-09-24).** Netlify melayani
storefront publik dan VPS melayani API. Baseline code production yang dilaporkan
owner adalah `main @ 0769c2f`; PostgreSQL berada pada migration head
`c4a91f2e7b60`. Dokumen ini tidak mengizinkan deploy/restart/migration baru dan
tidak menyimpan nilai environment production.

## Arsitektur production saat ini

```text
viralinmas.biz.id
  -> Netlify / Next.js public-storefront
  -> HTTPS fetch ke https://api.viralinmas.biz.id/api/v1

api.viralinmas.biz.id
  -> Nginx HTTPS pada VPS
  -> FastAPI 127.0.0.1:8000
  -> PostgreSQL private/VPS
```

`router.viralinmas.biz.id` tetap milik 9Router dan berada di luar scope.
Payment Bot juga tetap runtime terpisah dan tidak boleh direstart atau
dikonfigurasi oleh prosedur storefront ini.

PM2 production yang dilaporkan owner menjalankan `payment-bot`, `9router`,
`viralinmas-api`, dan dedicated `viralinmas-login-bot`. Storefront Next.js tidak
berjalan sebagai proses PM2 production karena dilayani Netlify. Current
[`../../deploy/README.md`](../../deploy/README.md) mendokumentasikan workflow
split untuk sisi VPS dan secara eksplisit mengecualikan storefront, Payment
Bot, 9Router, serta legacy PM2 frontend.

## Netlify public storefront

Root [`../../netlify.toml`](../../netlify.toml) menetapkan:

- base directory `frontend`;
- build command `npm run build`;
- publish directory `.next`;
- `NEXT_PUBLIC_DEPLOYMENT_MODE=public-storefront`.

Netlify mendukung Next.js App Router melalui OpenNext tanpa plugin yang dipin.
Referensi resmi:

- <https://docs.netlify.com/build/frameworks/framework-setup-guides/nextjs/overview/>
- <https://docs.netlify.com/build/configure-builds/monorepos/>

Set environment non-secret berikut di Netlify:

```text
NEXT_PUBLIC_DEPLOYMENT_MODE=public-storefront
NEXT_PUBLIC_API_BASE_URL=https://api.viralinmas.biz.id/api/v1
NEXT_PUBLIC_CUSTOMER_LOGIN_BOT_USERNAME=<configured in Netlify>
```

Build public-storefront menolak API base yang kosong, bukan URL absolut
HTTP(S), mengandung credential/query/fragment, atau tidak berakhir `/api/v1`.
Dalam Netlify production (`CONTEXT=production`), nilainya wajib persis URL di
atas.

Username bot publik bukan secret, tetapi nilainya tetap dikelola di Netlify dan
tidak disalin ke repository. Jangan menaruh `DATABASE_URL`, token Telegram,
KlikQRIS/Midtrans/DOKU key,
admin password, cookie/session token, atau secret backend lain di Netlify.

Mode ini mengizinkan `/`, `/products`, `/products/[slug]`, `/faq`, `/docs`,
`/demo` (data simulasi), dan `/checkout/*`. `/admin`, `/admin/*`, `/login`,
`/app`, dan `/app/*` tetap di-redirect ke `/`; link Portal Admin/Owner juga
tidak dirender. Checkout melakukan login Telegram di dalam route publiknya dan
semua create/status API tetap memerlukan HttpOnly customer session. Mode
default lokal tetap `full`, sehingga development dan deployment full-VPS lama
tidak berubah otomatis.

## Backend API dan Customer Login Bot di VPS

Gunakan template:

- Nginx TLS-ready: `deploy/nginx/api.viralinmas.biz.id.conf`;
- Nginx HTTP bootstrap: `deploy/nginx/api.viralinmas.biz.id.bootstrap.conf`;
- environment names: `deploy/split-backend.env.example`.

> **ENV SCOPE NOTE:** `split-backend.env.example` covers FastAPI and the
> dedicated Customer Login Bot on the VPS. It intentionally omits legacy
> full-VPS operator variables
> (`TOKEN`, `OWNER_IDS`, `PAYMENT_DATABASE_URL`, `SHARED_DATABASE_URL`,
> `PAYMENT_STORAGE_BACKEND`) and Payment Bot runtime variables, because in the
> split model the Payment Bot runs separately under its own
> `payment.env` and the frontend is a Netlify-managed Next.js storefront.
> `production-web.env.example` is the superset used by the current Web VPS
> deploy workflow; `split-backend.env.example` is the minimal split contract.
> Neither template authorizes loading `payment.env`. A legacy full-stack
> rollback requires a separate, explicitly reviewed procedure; do not merge
> Web and Payment environment files.

Nginx hanya mem-proxy API ke `127.0.0.1:8000`. FastAPI jangan bind ke alamat
publik. Template mematikan directory listing, menolak path selain root dan
`/api/`, meneruskan proxy headers, serta memakai timeout dan request-size
limit eksplisit. Template TLS memakai syntax Nginx 1.24 yang kompatibel,
`listen 443 ssl http2;`, bukan directive `http2 on;` yang tidak didukung pada
versi tersebut.

Command berikut dipertahankan sebagai referensi repair/reprovisioning oleh
owner; **jangan jalankan pada deployment live tanpa verifikasi DNS, backup,
revision, environment permission, Nginx syntax, dan sertifikat**:

```bash
install -m 644 deploy/nginx/api.viralinmas.biz.id.bootstrap.conf \
  /etc/nginx/sites-available/api.viralinmas.biz.id.conf
ln -s /etc/nginx/sites-available/api.viralinmas.biz.id.conf \
  /etc/nginx/sites-enabled/api.viralinmas.biz.id.conf
nginx -t
systemctl reload nginx
```

TLS final memakai sertifikat untuk `api.viralinmas.biz.id`. Jangan mengubah
konfigurasi `router.viralinmas.biz.id`.

## CORS dan CSRF

Backend saat ini memakai exact `FRONTEND_ORIGIN`, `allow_credentials=True`,
dan bukan wildcard. Target split harus memakai:

```text
FRONTEND_ORIGIN=https://viralinmas.biz.id
CSRF_ALLOWED_ORIGINS=https://viralinmas.biz.id
```

Public catalog memakai GET sehingga tidak melemahkan CSRF. Mutation tetap
melewati pemeriksaan Origin/Referer production. Preflight harus mengembalikan
`Access-Control-Allow-Origin` yang persis sama dengan origin frontend.

## Cookie/session

Admin dan customer cookie saat ini HttpOnly, Secure pada production,
SameSite=Lax, path `/`, tanpa atribut Domain. Cookie yang diterbitkan API
menjadi host-only untuk `api.viralinmas.biz.id`, dan browser fetch memerlukan
`credentials: include` serta CORS exact-origin. Kedua subdomain masih
same-site selama sama-sama HTTPS, tetapi tetap cross-origin.

Public-storefront tetap memblokir UI admin `/login` dan portal `/app`.
`/checkout/*` memakai challenge/exchange Telegram yang sudah kanonis di dalam
UI checkout. Cookie customer diterbitkan oleh API dan tetap host-only untuk
`api.viralinmas.biz.id`; browser mengirimnya hanya pada credentialed API fetch.
Jangan memperlebar atribut `Domain`.

## Public checkout security contract

- Checkout bukan anonymous checkout: customer wajib membuktikan Telegram
  identity dan mempunyai customer session yang valid.
- Browser hanya mengirim product slug, offer slug, dan idempotency key. Harga,
  currency, hierarchy, offer type, serta snapshot order berasal dari database.
- Provider tidak dapat dipilih browser. Server gate + allowlist V1 memilih
  `DOKU_CHECKOUT_SANDBOX`; default deployment tetap disabled.
- URL provider disimpan hanya setelah adapter dan public boundary memvalidasi
  HTTPS + hostname DOKU sandbox/staging. Credential, signature, raw provider
  payload, internal id, dan provider payment id tidak masuk response publik.
- Status lookup selalu memakai customer ownership; cross-customer dan unknown
  reference sama-sama 404. Tidak ada public sequential-id lookup.
- Provider return tidak mempunyai otoritas status. PAID hanya berasal dari
  verified provider evidence dan satu service kanonis menyinkronkan payment ke
  order secara idempotent tanpa menurunkan state terminal.

## Repository defaults dan batas bukti production

Template repository tetap fail-closed dan mempertahankan:

- seluruh execution gate Telegram `false`;
- `COMMERCE_PAYMENT_GATEWAY_ENABLED=false`;
- `COMMERCE_PAYMENT_GATEWAY_SANDBOX_MODE=true`;
- credential provider kosong;
- token login bot serta proof secret kosong.

Production tidak mengikuti placeholder kosong tersebut: menurut evidence owner,
dedicated `viralinmas-login-bot` sudah operational dan frontend memakai
`NEXT_PUBLIC_CUSTOMER_LOGIN_BOT_USERNAME`. Nilai token/key/secret tidak dibaca
atau disalin. DOKU sandbox create juga berhasil dan halaman staging dapat
dibuka dengan opsi QRIS serta e-wallet. Bukti ini tidak membuktikan transaksi
`SUCCESS` diterima webhook atau payment/order berubah menjadi `PAID`.

Credential KlikQRIS sandbox tidak boleh dipromosikan menjadi credential
production. Payment Bot dan Monitor Bot bukan bagian deployment storefront.

## Migration dan dependency

Backend tetap memerlukan Python dependency terkunci, PostgreSQL yang identitas
dan backup-nya diverifikasi, serta Alembic single-head/current/check sebelum
migration production berikutnya. Head production saat ini dilaporkan
`c4a91f2e7b60`; tidak ada migration production yang dijalankan dalam
rekonsiliasi dokumen ini. Split frontend tidak mengubah schema dan tidak memberi
izin menjalankan migration.

## Midtrans/storefront readiness

- Brand dan deskripsi layanan: tersedia.
- Katalog dan detail produk: tersedia dari public catalog API.
- Jalur kontak: tombol Telegram admin tersedia.
- Harga publik/final: tersedia dari catalog API dan diverifikasi ulang server.
- Privacy/terms/legal publik: tersedia.
- Checkout/payment gateway: DOKU sandbox create dan staging checkout sudah
  terbukti pada production topology; QRIS dan e-wallet terlihat pada staging.
- Payment completion: real `SUCCESS` → verified webhook → canonical `PAID`
  belum terbukti end to end; COM-008 dan COM-009 tetap `PROSES`.

Perubahan production berikutnya tetap memerlukan review owner atas provider,
callback/return URL, migration, dan bukti live-sandbox yang tersisa. Dokumen ini
bukan izin deploy atau transaksi uang nyata.
