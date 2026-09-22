# Public Commerce Split Deployment

## Status

**PREPARATION ONLY — NOT DEPLOYED.** Dokumen ini menyiapkan target baru untuk
storefront publik. Dokumen ini tidak membuktikan DNS, Netlify, TLS, VPS, atau
runtime production sudah dikonfigurasi.

## Target arsitektur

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

Runbook lama [`../../deploy/README.md`](../../deploy/README.md) masih
mendokumentasikan target full-VPS/same-origin. Ia bukan bukti bahwa target
split ini sudah live.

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
```

Build public-storefront menolak API base yang kosong, bukan URL absolut
HTTP(S), mengandung credential/query/fragment, atau tidak berakhir `/api/v1`.
Dalam Netlify production (`CONTEXT=production`), nilainya wajib persis URL di
atas.

Jangan menaruh `DATABASE_URL`, token Telegram, KlikQRIS/Midtrans/DOKU key,
admin password, cookie/session token, atau secret backend lain di Netlify.

Mode ini mengizinkan `/`, `/products`, `/products/[slug]`, `/faq`, `/docs`, dan
`/demo` (data simulasi). `/admin`, `/admin/*`, `/login`, `/app`, dan `/app/*`
di-redirect ke `/`; link Portal Admin/Owner juga tidak dirender. Mode default
lokal tetap `full`, sehingga development dan deployment full-VPS lama tidak
berubah otomatis.

## Backend API VPS

Gunakan template:

- Nginx TLS-ready: `deploy/nginx/api.viralinmas.biz.id.conf`;
- Nginx HTTP bootstrap: `deploy/nginx/api.viralinmas.biz.id.bootstrap.conf`;
- environment names: `deploy/split-backend.env.example`.

Nginx hanya mem-proxy API ke `127.0.0.1:8000`. FastAPI jangan bind ke alamat
publik. Template mematikan directory listing, menolak path selain root dan
`/api/`, meneruskan proxy headers, serta memakai timeout dan request-size
limit eksplisit.

Aktivasi berikut hanya contoh untuk tindakan owner yang terotorisasi; **jangan
jalankan sebelum DNS, backup, revision, environment permission, Nginx syntax,
dan sertifikat diverifikasi**:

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

Public-storefront sengaja memblokir UI `/login` dan `/app`, jadi session flow
tidak menjadi deployment gate batch ini. Jangan memperlebar `Domain` cookie;
review terpisah wajib dilakukan sebelum mengaktifkan auth lintas subdomain.

## Fail-closed production gates

Template split mempertahankan:

- seluruh execution gate Telegram `false`;
- `COMMERCE_PAYMENT_GATEWAY_ENABLED=false`;
- `COMMERCE_PAYMENT_GATEWAY_SANDBOX_MODE=true`;
- credential provider kosong;
- customer login bot/proof secret kosong sampai enablement terpisah.

Credential KlikQRIS sandbox tidak boleh dipromosikan menjadi credential
production. Payment Bot dan Monitor Bot bukan bagian deployment storefront.

## Migration dan dependency

Backend tetap memerlukan Python dependency terkunci, PostgreSQL yang identitas
dan backup-nya diverifikasi, serta Alembic single-head/current/check sebelum
migration production. Split frontend tidak mengubah schema dan tidak memberi
izin menjalankan migration.

## Midtrans/storefront readiness

- Brand dan deskripsi layanan: tersedia.
- Katalog dan detail produk: tersedia dari public catalog API.
- Jalur kontak: tombol Telegram admin tersedia.
- Harga publik/final: **belum tersedia**.
- Privacy/terms/legal publik: **belum tersedia**.
- Checkout/payment gateway aktif: **tidak ada dan tidak diklaim**.

**MIDTRANS STOREFRONT READY: BLOCKED BY OWNER PRICING.** Owner juga perlu
menetapkan dan mereview privacy/terms/legal sebelum registrasi/aktivasi payment
gateway. Jangan mengarang harga atau legal terms di source.
