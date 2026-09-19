> **HISTORICAL DOCUMENT:** Dokumen ini dipertahankan untuk riwayat perencanaan. Source of truth terbaru adalah `README.md` dan `docs/MIGRATION_PARITY.md`.

VIRALINMAS
MASTER PROJECT CHECKLIST & CURRENT STATUS
Execution Companion to PRD v2.0 — Version 2.1
Dokumen | Master checklist keseluruhan platform, status production, backlog, release gate, dan urutan kerja berikutnya.
Dokumen
Master checklist keseluruhan platform, status production, backlog, release gate, dan urutan kerja berikutnya.
Snapshot | 7 September 2026 — setelah Payment Bot PostgreSQL cutover, Web API production, frontend, domain, HTTPS, dan owner login berhasil.
Snapshot
7 September 2026 — setelah Payment Bot PostgreSQL cutover, Web API production, frontend, domain, HTTPS, dan owner login berhasil.
Target pengguna | Owner / solo developer VIRALINMAS.
Target pengguna
Owner / solo developer VIRALINMAS.
Sumber acuan | PRD v2.0 + hasil implementasi, staging rehearsal, production cutover, dan keputusan terbaru project.
Sumber acuan
PRD v2.0 + hasil implementasi, staging rehearsal, production cutover, dan keputusan terbaru project.
Keamanan | Tidak memuat password, bot token, 2FA, database password, atau secret lain.
Keamanan
Tidak memuat password, bot token, 2FA, database password, atau secret lain.
Prinsip:  Dokumen ini sengaja lebih operasional daripada PRD. Gunakan sebagai “satu daftar kerja utama”. Bila ada konflik, source code terbaru + keputusan owner + hasil production terbaru menjadi acuan tertinggi.
Prinsip: Dokumen ini sengaja lebih operasional daripada PRD. Gunakan sebagai “satu daftar kerja utama”. Bila ada konflik, source code terbaru + keputusan owner + hasil production terbaru menjadi acuan tertinggi.
1. Executive Status — Kondisi Project Saat Ini
ID | Checklist / Deliverable | Status | Catatan / Exit Criteria
ID
Checklist / Deliverable
Status
Catatan / Exit Criteria
1.1 | Payment Bot: migrasi SQLite → PostgreSQL production | DONE | Final freeze, snapshot, import, reconciliation, runtime PostgreSQL online.
1.1
Payment Bot: migrasi SQLite → PostgreSQL production
DONE
Final freeze, snapshot, import, reconciliation, runtime PostgreSQL online.
1.2 | Payment production data reconciliation | DONE | 653 users, 5 packages, 154 transactions, 379 member links, 325 entitlements + non-core data terverifikasi.
1.2
Payment production data reconciliation
DONE
653 users, 5 packages, 154 transactions, 379 member links, 325 entitlements + non-core data terverifikasi.
1.3 | Web API production | DONE | FastAPI production aktif, healthcheck OK, PostgreSQL production terhubung.
1.3
Web API production
DONE
FastAPI production aktif, healthcheck OK, PostgreSQL production terhubung.
1.4 | Frontend management production | DONE | Next.js production aktif dan halaman login dapat diakses.
1.4
Frontend management production
DONE
Next.js production aktif dan halaman login dapat diakses.
1.5 | Domain + DNS + HTTPS | DONE | viralinmas.biz.id aktif, A/CNAME benar, TLS aktif.
1.5
Domain + DNS + HTTPS
DONE
viralinmas.biz.id aktif, A/CNAME benar, TLS aktif.
1.6 | Owner production login | DONE | Owner dapat login; credential sengaja tidak dicatat di dokumen.
1.6
Owner production login
DONE
Owner dapat login; credential sengaja tidak dicatat di dokumen.
1.7 | Rollback path | DONE | Old SQLite runtime + final snapshot + runtime archive tetap disimpan.
1.7
Rollback path
DONE
Old SQLite runtime + final snapshot + runtime archive tetap disimpan.
1.8 | Final PM2 naming / cleanup | BELUM | Masih ada process lama stopped dan process baru bernama payment-bot-pg.
1.8
Final PM2 naming / cleanup
BELUM
Masih ada process lama stopped dan process baru bernama payment-bot-pg.
1.9 | Production monitoring + automated backup | BELUM | Belum ada job pg_dump harian, alert, atau health watcher formal.
1.9
Production monitoring + automated backup
BELUM
Belum ada job pg_dump harian, alert, atau health watcher formal.
1.10 | Full real-payment production E2E | BELUM | Jangan dianggap selesai sampai checkout/payment gateway real flow tersedia dan diuji.
1.10
Full real-payment production E2E
BELUM
Jangan dianggap selesai sampai checkout/payment gateway real flow tersedia dan diuji.
Domain production | https://viralinmas.biz.id
Domain production
https://viralinmas.biz.id
VPS | [REDACTED INFRASTRUCTURE ADDRESS] — Ubuntu 24.04.4 LTS
VPS
[REDACTED INFRASTRUCTURE ADDRESS] — Ubuntu 24.04.4 LTS
Resource VPS | 1 vCPU, ~961 MiB RAM, 1 GiB swap
Resource VPS
1 vCPU, ~961 MiB RAM, 1 GiB swap
PostgreSQL | Local-only 127.0.0.1:5432; database: viralinmas_prod
PostgreSQL
Local-only 127.0.0.1:5432; database: viralinmas_prod
Payment runtime baru | /root/viralinmas/payment-next
Payment runtime baru
/root/viralinmas/payment-next
Web runtime | /root/viralinmas/web
Web runtime
/root/viralinmas/web
Shared env/markers | /root/viralinmas/shared
Shared env/markers
/root/viralinmas/shared
Legacy runtime rollback | /root/payment/refactor-bot
Legacy runtime rollback
/root/payment/refactor-bot
PM2 target state | payment-bot-pg online; viralinmas-api online; viralinmas-web online; legacy payment-bot stopped
PM2 target state
payment-bot-pg online; viralinmas-api online; viralinmas-web online; legacy payment-bot stopped
2. Status Legend & Prioritas
Kode | Arti | Status | Penggunaan
Kode
Arti
Status
Penggunaan
S1 | DONE | DONE | Sudah diuji/terverifikasi pada level yang disebutkan.
S1
DONE
DONE
Sudah diuji/terverifikasi pada level yang disebutkan.
S2 | PROSES | PROSES | Sedang dikerjakan atau sudah sebagian tetapi belum memenuhi exit criteria.
S2
PROSES
PROSES
Sedang dikerjakan atau sudah sebagian tetapi belum memenuhi exit criteria.
S3 | BELUM | BELUM | Belum dikerjakan / belum diverifikasi.
S3
BELUM
BELUM
Belum dikerjakan / belum diverifikasi.
S4 | DEFERRED | DEFERRED | Sengaja ditunda agar fokus tidak pecah.
S4
DEFERRED
DEFERRED
Sengaja ditunda agar fokus tidak pecah.
P0 — menjaga pendapatan dan akses production; error pada area ini harus didahulukan.
P1 — membuat Payment Bot + Web benar-benar operasional, aman, mudah di-maintain.
P2 — commerce/customer portal/payment gateway yang menambah kemampuan bisnis.
P3 — Media Bot, support automation, rental/source delivery, dan ekspansi platform.
3. Target Architecture — Source of Truth
PostgreSQL adalah source of truth bersama untuk Payment domain setelah cutover production.
Payment Bot dan Web merupakan runtime terpisah yang membaca/menulis domain data yang sama melalui service/repository masing-masing.
Telegram Bot tetap runtime independen; Web adalah control plane, bukan pengganti bot runtime.
Frontend tidak boleh menyimpan secret, melakukan otorisasi sendiri, atau menjadi source of truth bisnis.
Telegram identity memakai telegram_user_id sebagai key stabil; username hanya profile/display field.
Financial data, entitlement, provisioning/member-link, dan Telegram membership harus tetap dipisah secara konsep.
ID | Checklist / Deliverable | Status | Catatan / Exit Criteria
ID
Checklist / Deliverable
Status
Catatan / Exit Criteria
A1 | Shared PostgreSQL Payment domain | DONE | Bot + Web shared staging E2E dan production cutover berhasil.
A1
Shared PostgreSQL Payment domain
DONE
Bot + Web shared staging E2E dan production cutover berhasil.
A2 | Repository/storage abstraction Payment Bot | DONE | Direct runtime SQLite blocker menjadi 0 pada convergence gate.
A2
Repository/storage abstraction Payment Bot
DONE
Direct runtime SQLite blocker menjadi 0 pada convergence gate.
A3 | Web control-plane API | DONE | Production health + database OK.
A3
Web control-plane API
DONE
Production health + database OK.
A4 | Frontend management dashboard | DONE | Production runtime aktif dan login bekerja.
A4
Frontend management dashboard
DONE
Production runtime aktif dan login bekerja.
A5 | Telegram execution from Web queue/worker | PROSES | Foundation tersedia; production live execution sengaja masih dibatasi/gated.
A5
Telegram execution from Web queue/worker
PROSES
Foundation tersedia; production live execution sengaja masih dibatasi/gated.
A6 | Public storefront + customer commerce domain | PROSES | Foundation/catalog ada; checkout/customer portal belum selesai.
A6
Public storefront + customer commerce domain
PROSES
Foundation/catalog ada; checkout/customer portal belum selesai.
A7 | Media Bot shared-platform integration | DEFERRED | Ditunda sampai Payment operational baseline matang.
A7
Media Bot shared-platform integration
DEFERRED
Ditunda sampai Payment operational baseline matang.
4. Production Infrastructure & Deployment Checklist
ID | Checklist / Deliverable | Status | Catatan / Exit Criteria
ID
Checklist / Deliverable
Status
Catatan / Exit Criteria
INF-01 | Swap 1 GiB aktif + swappiness rendah | DONE | Menambah safety margin VPS 1 GiB.
INF-01
Swap 1 GiB aktif + swappiness rendah
DONE
Menambah safety margin VPS 1 GiB.
INF-02 | PostgreSQL local-only | DONE | Listen 127.0.0.1:5432; tidak expose ke internet.
INF-02
PostgreSQL local-only
DONE
Listen 127.0.0.1:5432; tidak expose ke internet.
INF-03 | PostgreSQL low-memory tuning | DONE | shared_buffers/max_connections/work_mem disesuaikan untuk VPS kecil.
INF-03
PostgreSQL low-memory tuning
DONE
shared_buffers/max_connections/work_mem disesuaikan untuk VPS kecil.
INF-04 | Nginx production | DONE | Reverse proxy frontend + /api/.
INF-04
Nginx production
DONE
Reverse proxy frontend + /api/.
INF-05 | TLS/HTTPS | DONE | Let’s Encrypt/Certbot aktif untuk viralinmas.biz.id.
INF-05
TLS/HTTPS
DONE
Let’s Encrypt/Certbot aktif untuk viralinmas.biz.id.
INF-06 | DNS root A record | DONE | @ → [REDACTED INFRASTRUCTURE ADDRESS].
INF-06
DNS root A record
DONE
@ → [REDACTED INFRASTRUCTURE ADDRESS].
INF-07 | DNS www CNAME | DONE | www → viralinmas.biz.id.
INF-07
DNS www CNAME
DONE
www → viralinmas.biz.id.
INF-08 | PM2 process persistence | DONE | pm2 save dilakukan setelah production services berjalan.
INF-08
PM2 process persistence
DONE
pm2 save dilakukan setelah production services berjalan.
INF-09 | OS restart/update maintenance window | BELUM | Server memberi “restart required”; lakukan nanti saat maintenance terencana.
INF-09
OS restart/update maintenance window
BELUM
Server memberi “restart required”; lakukan nanti saat maintenance terencana.
INF-10 | VPS upgrade plan | BELUM | 1 GiB cukup untuk saat ini tetapi margin kecil; upgrade sebelum traffic/dashboard berat.
INF-10
VPS upgrade plan
BELUM
1 GiB cukup untuk saat ini tetapi margin kecil; upgrade sebelum traffic/dashboard berat.
5. Payment Bot — Master Checklist
ID | Checklist / Deliverable | Status | Catatan / Exit Criteria
ID
Checklist / Deliverable
Status
Catatan / Exit Criteria
PB-01 | Production Telegram runtime stabil | DONE | Runtime PostgreSQL berhasil start; log recovery clean.
PB-01
Production Telegram runtime stabil
DONE
Runtime PostgreSQL berhasil start; log recovery clean.
PB-02 | Storage backend postgres | DONE | PAYMENT_STORAGE_BACKEND=postgres production.
PB-02
Storage backend postgres
DONE
PAYMENT_STORAGE_BACKEND=postgres production.
PB-03 | Core users/packages/transactions | DONE | Repository convergence + production import selesai.
PB-03
Core users/packages/transactions
DONE
Repository convergence + production import selesai.
PB-04 | Transaction items | DONE | Schema/repository tersedia; source saat cutover 0 row.
PB-04
Transaction items
DONE
Schema/repository tersedia; source saat cutover 0 row.
PB-05 | VIP entitlements | DONE | 325 entitlements hasil reconciliation.
PB-05
VIP entitlements
DONE
325 entitlements hasil reconciliation.
PB-06 | Member links | DONE | 379 rows hasil reconciliation.
PB-06
Member links
DONE
379 rows hasil reconciliation.
PB-07 | Promo + reservations | DONE | 2 promos; reservations 0 saat cutover.
PB-07
Promo + reservations
DONE
2 promos; reservations 0 saat cutover.
PB-08 | Manual claims | DONE | Model/repository/importer selesai; 0 row saat cutover.
PB-08
Manual claims
DONE
Model/repository/importer selesai; 0 row saat cutover.
PB-09 | Settings + main caption | DONE | Operational settings termasuk main_caption dipetakan.
PB-09
Settings + main caption
DONE
Operational settings termasuk main_caption dipetakan.
PB-10 | Channels | DONE | Legacy testimonial/connected channel dipetakan ke payment_channels.
PB-10
Channels
DONE
Legacy testimonial/connected channel dipetakan ke payment_channels.
PB-11 | Broadcast templates | DONE | 8 templates terimpor.
PB-11
Broadcast templates
DONE
8 templates terimpor.
PB-12 | Support tickets | DONE | 22 legacy contact messages/support tickets terimpor.
PB-12
Support tickets
DONE
22 legacy contact messages/support tickets terimpor.
PB-13 | VS configs + bot admins | DONE | 3 VS configs + 1 bot admin terimpor.
PB-13
VS configs + bot admins
DONE
3 VS configs + 1 bot admin terimpor.
PB-14 | Runtime state bridge | DONE | payment_runtime_state tersedia; source 0 saat cutover.
PB-14
Runtime state bridge
DONE
payment_runtime_state tersedia; source 0 saat cutover.
PB-15 | Rejoin pending | DONE | 3 rows terimpor pada dedicated table.
PB-15
Rejoin pending
DONE
3 rows terimpor pada dedicated table.
PB-16 | Recovery startup reconciliation | DONE | Startup log menunjukkan semua recovery counters 0.
PB-16
Recovery startup reconciliation
DONE
Startup log menunjukkan semua recovery counters 0.
PB-17 | Direct SQLite runtime blocker | DONE | Final convergence gate target 0 blocker.
PB-17
Direct SQLite runtime blocker
DONE
Final convergence gate target 0 blocker.
PB-18 | Rename PM2 payment-bot-pg → payment-bot | BELUM | Lakukan setelah stability window; jangan korbankan rollback cepat.
PB-18
Rename PM2 payment-bot-pg → payment-bot
BELUM
Lakukan setelah stability window; jangan korbankan rollback cepat.
PB-19 | Delete old SQLite runtime | DEFERRED | Jangan hapus minimal sampai stability + backup/restore drill baru PASS.
PB-19
Delete old SQLite runtime
DEFERRED
Jangan hapus minimal sampai stability + backup/restore drill baru PASS.
PB-20 | Real purchase/payment E2E | BELUM | Saat payment gateway/checkout tersedia, uji real low-value transaction secara terkontrol.
PB-20
Real purchase/payment E2E
BELUM
Saat payment gateway/checkout tersedia, uji real low-value transaction secara terkontrol.
6. Web Management — Backend & Frontend Checklist
ID | Checklist / Deliverable | Status | Catatan / Exit Criteria
ID
Checklist / Deliverable
Status
Catatan / Exit Criteria
WEB-01 | FastAPI production runtime | DONE | viralinmas-api aktif di 127.0.0.1:8000.
WEB-01
FastAPI production runtime
DONE
viralinmas-api aktif di 127.0.0.1:8000.
WEB-02 | Production DB health | DONE | /api/v1/health menunjukkan production + DB ok.
WEB-02
Production DB health
DONE
/api/v1/health menunjukkan production + DB ok.
WEB-03 | Alembic production head | DONE | Runtime-state schema sudah masuk production sebelum import.
WEB-03
Alembic production head
DONE
Runtime-state schema sudah masuk production sebelum import.
WEB-04 | Owner auth | DONE | Owner production dibuat/reset dan login berhasil.
WEB-04
Owner auth
DONE
Owner production dibuat/reset dan login berhasil.
WEB-05 | RBAC owner/admin | DONE | Foundation tersedia; perlu regression saat fitur admin bertambah.
WEB-05
RBAC owner/admin
DONE
Foundation tersedia; perlu regression saat fitur admin bertambah.
WEB-06 | Audit logs | DONE | Foundation sudah tersedia dari baseline Web.
WEB-06
Audit logs
DONE
Foundation sudah tersedia dari baseline Web.
WEB-07 | Payment read management | DONE | Users, transactions, packages, entitlements, member links, claims tersedia pada API baseline.
WEB-07
Payment read management
DONE
Users, transactions, packages, entitlements, member links, claims tersedia pada API baseline.
WEB-08 | Frontend production build | DONE | Next.js production runtime berjalan pada localhost:3000.
WEB-08
Frontend production build
DONE
Next.js production runtime berjalan pada localhost:3000.
WEB-09 | Reverse proxy root → frontend | DONE | Nginx root route ke Next.js.
WEB-09
Reverse proxy root → frontend
DONE
Nginx root route ke Next.js.
WEB-10 | Reverse proxy /api/ → FastAPI | DONE | Nginx API route aktif.
WEB-10
Reverse proxy /api/ → FastAPI
DONE
Nginx API route aktif.
WEB-11 | Frontend CORS origin production | DONE | Origin production diarahkan ke https://viralinmas.biz.id.
WEB-11
Frontend CORS origin production
DONE
Origin production diarahkan ke https://viralinmas.biz.id.
WEB-12 | Public root/storefront smoke | BELUM | Verifikasi root/product/pricing/demo route production secara visual.
WEB-12
Public root/storefront smoke
BELUM
Verifikasi root/product/pricing/demo route production secara visual.
WEB-13 | Management responsive/mobile QA | BELUM | Belum ada formal browser/mobile regression production.
WEB-13
Management responsive/mobile QA
BELUM
Belum ada formal browser/mobile regression production.
WEB-14 | Error pages / 404 / 500 UX | BELUM | Tambahkan dan uji.
WEB-14
Error pages / 404 / 500 UX
BELUM
Tambahkan dan uji.
WEB-15 | Security headers / CSP / HSTS review | BELUM | Nginx/app hardening tahap berikut.
WEB-15
Security headers / CSP / HSTS review
BELUM
Nginx/app hardening tahap berikut.
7. Production Data Reconciliation Snapshot
users | 653
users
653
vip_packages | 5
vip_packages
5
transactions | 154
transactions
154
transaction_items | 0
transaction_items
0
member_links | 379
member_links
379
manual_claims | 0
manual_claims
0
vip_entitlements | 325
vip_entitlements
325
promos | 2
promos
2
promo_reservations | 0
promo_reservations
0
rejoin_pending | 3
rejoin_pending
3
payment_settings | 1
payment_settings
1
payment_channels | 3
payment_channels
3
broadcast_templates | 8
broadcast_templates
8
payment_support_tickets | 22
payment_support_tickets
22
payment_vs_configs | 3
payment_vs_configs
3
payment_bot_admins | 1
payment_bot_admins
1
payment_runtime_state | 0
payment_runtime_state
0
Baseline:  Angka ini adalah snapshot saat final production reconciliation. Setelah bot live, users/transactions dan tabel operasional dapat bertambah; gunakan ini sebagai baseline audit, bukan angka permanen.
Baseline: Angka ini adalah snapshot saat final production reconciliation. Setelah bot live, users/transactions dan tabel operasional dapat bertambah; gunakan ini sebagai baseline audit, bukan angka permanen.
8. Database, Backup & Disaster Recovery
ID | Checklist / Deliverable | Status | Catatan / Exit Criteria
ID
Checklist / Deliverable
Status
Catatan / Exit Criteria
DB-01 | Final freeze before production import | DONE | Old bot dihentikan sebelum snapshot final dibuat.
DB-01
Final freeze before production import
DONE
Old bot dihentikan sebelum snapshot final dibuat.
DB-02 | Final SQLite integrity_check | DONE | Snapshot diverifikasi sebelum import.
DB-02
Final SQLite integrity_check
DONE
Snapshot diverifikasi sebelum import.
DB-03 | Final SHA256 recorded | DONE | Hash snapshot disimpan bersama cutover backup.
DB-03
Final SHA256 recorded
DONE
Hash snapshot disimpan bersama cutover backup.
DB-04 | Old runtime archive | DONE | Archive runtime lama disimpan untuk rollback.
DB-04
Old runtime archive
DONE
Archive runtime lama disimpan untuk rollback.
DB-05 | LAST_CUTOVER_BACKUP marker | DONE | Lokasi cutover backup tercatat di shared marker.
DB-05
LAST_CUTOVER_BACKUP marker
DONE
Lokasi cutover backup tercatat di shared marker.
DB-06 | Production importer safety gate | DONE | Production target exact match; --replace dilarang; allow flag hanya cutover.
DB-06
Production importer safety gate
DONE
Production target exact match; --replace dilarang; allow flag hanya cutover.
DB-07 | Daily pg_dump automation | BELUM | P0/P1 berikutnya: backup otomatis + retention.
DB-07
Daily pg_dump automation
BELUM
P0/P1 berikutnya: backup otomatis + retention.
DB-08 | Off-server backup copy | BELUM | Jangan hanya simpan backup di VPS yang sama.
DB-08
Off-server backup copy
BELUM
Jangan hanya simpan backup di VPS yang sama.
DB-09 | PostgreSQL restore drill | BELUM | Lakukan ke DB isolated dan verifikasi counts/checksum/logical consistency.
DB-09
PostgreSQL restore drill
BELUM
Lakukan ke DB isolated dan verifikasi counts/checksum/logical consistency.
DB-10 | Backup encryption / access policy | BELUM | Tentukan lokasi private dan permission 600/700.
DB-10
Backup encryption / access policy
BELUM
Tentukan lokasi private dan permission 600/700.
DB-11 | Legacy SQLite retention window | PROSES | Tetap simpan beberapa hari sampai PostgreSQL stabil dan restore drill PASS.
DB-11
Legacy SQLite retention window
PROSES
Tetap simpan beberapa hari sampai PostgreSQL stabil dan restore drill PASS.
9. Telegram Execution, Membership & Safety
ID | Checklist / Deliverable | Status | Catatan / Exit Criteria
ID
Checklist / Deliverable
Status
Catatan / Exit Criteria
TG-01 | Payment Bot direct Telegram execution | DONE | Production bot runtime berjalan normal.
TG-01
Payment Bot direct Telegram execution
DONE
Production bot runtime berjalan normal.
TG-02 | Web Telegram live execution default OFF | DONE | Production Web sengaja aman/gated.
TG-02
Web Telegram live execution default OFF
DONE
Production Web sengaja aman/gated.
TG-03 | Membership production worker identity guard | DONE | Expected bot ID/getMe exact match guard sudah dibuat.
TG-03
Membership production worker identity guard
DONE
Expected bot ID/getMe exact match guard sudah dibuat.
TG-04 | Membership execute-production CLI guard | DONE | Production worker butuh explicit production execution mode.
TG-04
Membership execute-production CLI guard
DONE
Production worker butuh explicit production execution mode.
TG-05 | Web-originated membership action live smoke | BELUM | Aktifkan hanya saat perlu dan lakukan 1 controlled user action.
TG-05
Web-originated membership action live smoke
BELUM
Aktifkan hanya saat perlu dan lakukan 1 controlled user action.
TG-06 | Queue retry/dead-letter operational SOP | BELUM | Tentukan batas retry, manual replay, dan audit.
TG-06
Queue retry/dead-letter operational SOP
BELUM
Tentukan batas retry, manual replay, dan audit.
TG-07 | Bot token rotation SOP | BELUM | Dokumentasikan tanpa menaruh token di repo/chat.
TG-07
Bot token rotation SOP
BELUM
Dokumentasikan tanpa menaruh token di repo/chat.
10. Security, Secrets & Owner Access
ID | Checklist / Deliverable | Status | Catatan / Exit Criteria
ID
Checklist / Deliverable
Status
Catatan / Exit Criteria
SEC-01 | Secrets tidak disimpan di source code | DONE | Environment files digunakan; dokumen ini juga tidak menyimpan secret.
SEC-01
Secrets tidak disimpan di source code
DONE
Environment files digunakan; dokumen ini juga tidak menyimpan secret.
SEC-02 | VPS shared env permission | DONE | Shared folder/file dibuat restricted.
SEC-02
VPS shared env permission
DONE
Shared folder/file dibuat restricted.
SEC-03 | PostgreSQL tidak expose publik | DONE | Listen localhost saja.
SEC-03
PostgreSQL tidak expose publik
DONE
Listen localhost saja.
SEC-04 | Owner Web password hashed | DONE | Owner dibuat melalui backend password hashing.
SEC-04
Owner Web password hashed
DONE
Owner dibuat melalui backend password hashing.
SEC-05 | Separate owner/admin roles | DONE | RBAC baseline tersedia.
SEC-05
Separate owner/admin roles
DONE
RBAC baseline tersedia.
SEC-06 | SSH key-based login | BELUM | Saat ini login password masih tampak digunakan; pindah ke SSH key lalu harden password auth.
SEC-06
SSH key-based login
BELUM
Saat ini login password masih tampak digunakan; pindah ke SSH key lalu harden password auth.
SEC-07 | Firewall/UFW explicit rules | BELUM | Allow hanya 22/80/443 sesuai kebutuhan; DB tetap local.
SEC-07
Firewall/UFW explicit rules
BELUM
Allow hanya 22/80/443 sesuai kebutuhan; DB tetap local.
SEC-08 | Fail2ban / brute-force protection | BELUM | Tambahkan setelah SSH/UFW ditata.
SEC-08
Fail2ban / brute-force protection
BELUM
Tambahkan setelah SSH/UFW ditata.
SEC-09 | Web login rate-limit | BELUM | Tambahkan backend/nginx rate limit.
SEC-09
Web login rate-limit
BELUM
Tambahkan backend/nginx rate limit.
SEC-10 | Secret rotation inventory | BELUM | Buat daftar token/password yang harus dirotasi dan owner-only.
SEC-10
Secret rotation inventory
BELUM
Buat daftar token/password yang harus dirotasi dan owner-only.
SEC-11 | Team access model | BELUM | Ketika tim bertambah, gunakan least privilege; jangan share owner secrets.
SEC-11
Team access model
BELUM
Ketika tim bertambah, gunakan least privilege; jangan share owner secrets.
11. Monitoring, Logs & Operations
ID | Checklist / Deliverable | Status | Catatan / Exit Criteria
ID
Checklist / Deliverable
Status
Catatan / Exit Criteria
OPS-01 | PM2 logs available | DONE | Payment, API, frontend masing-masing punya PM2 logs.
OPS-01
PM2 logs available
DONE
Payment, API, frontend masing-masing punya PM2 logs.
OPS-02 | Service health endpoints | DONE | Web /api/v1/health tersedia.
OPS-02
Service health endpoints
DONE
Web /api/v1/health tersedia.
OPS-03 | Manual pm2 list operational check | DONE | Sudah digunakan selama release.
OPS-03
Manual pm2 list operational check
DONE
Sudah digunakan selama release.
OPS-04 | Automated uptime alert | BELUM | Pantau domain, API health, bot heartbeat.
OPS-04
Automated uptime alert
BELUM
Pantau domain, API health, bot heartbeat.
OPS-05 | Disk usage alert | BELUM | 20 GB VPS; alert sebelum >75–80%.
OPS-05
Disk usage alert
BELUM
20 GB VPS; alert sebelum >75–80%.
OPS-06 | Memory/swap alert | BELUM | VPS 1 GiB; penting karena PostgreSQL + Next.js + API + bot.
OPS-06
Memory/swap alert
BELUM
VPS 1 GiB; penting karena PostgreSQL + Next.js + API + bot.
OPS-07 | PostgreSQL backup alert | BELUM | Alert bila backup harian gagal.
OPS-07
PostgreSQL backup alert
BELUM
Alert bila backup harian gagal.
OPS-08 | Log rotation policy | BELUM | Audit PM2/Nginx/PostgreSQL log retention.
OPS-08
Log rotation policy
BELUM
Audit PM2/Nginx/PostgreSQL log retention.
OPS-09 | Incident runbook | BELUM | Minimal: bot down, DB down, disk full, bad deploy, token issue.
OPS-09
Incident runbook
BELUM
Minimal: bot down, DB down, disk full, bad deploy, token issue.
12. Git, CI/CD & Release Management
ID | Checklist / Deliverable | Status | Catatan / Exit Criteria
ID
Checklist / Deliverable
Status
Catatan / Exit Criteria
REL-01 | Web private GitHub repo | DONE | faiqulhikam07/viralinmas-web.
REL-01
Web private GitHub repo
DONE
faiqulhikam07/viralinmas-web.
REL-02 | Payment private GitHub repo | DONE | faiqulhikam07/bot-payment.
REL-02
Payment private GitHub repo
DONE
faiqulhikam07/bot-payment.
REL-03 | Payment PostgreSQL feature branch deployed | DONE | feat/postgres-storage-cutover; production runtime derived from this source.
REL-03
Payment PostgreSQL feature branch deployed
DONE
feat/postgres-storage-cutover; production runtime derived from this source.
REL-04 | Web production-readiness branch deployed | DONE | feat/payment-production-readiness source archived/uploaded ke VPS.
REL-04
Web production-readiness branch deployed
DONE
feat/payment-production-readiness source archived/uploaded ke VPS.
REL-05 | Working-tree cleanliness gates | DONE | Digunakan selama checkpoint sebelum push/deploy.
REL-05
Working-tree cleanliness gates
DONE
Digunakan selama checkpoint sebelum push/deploy.
REL-06 | Production release tag | BELUM | Buat tag immutable setelah stability window.
REL-06
Production release tag
BELUM
Buat tag immutable setelah stability window.
REL-07 | Merge feature branches to main | BELUM | Lakukan setelah production stabilization + final review.
REL-07
Merge feature branches to main
BELUM
Lakukan setelah production stabilization + final review.
REL-08 | Automated deploy pipeline | DEFERRED | Solo-dev stage: tetap manual tetapi checklist-driven dulu.
REL-08
Automated deploy pipeline
DEFERRED
Solo-dev stage: tetap manual tetapi checklist-driven dulu.
REL-09 | Release manifest per deploy | BELUM | Catat commit, migration head, DB backup, process list, timestamp.
REL-09
Release manifest per deploy
BELUM
Catat commit, migration head, DB backup, process list, timestamp.
13. Commerce / Payment Gateway / Customer Domain
ID | Checklist / Deliverable | Status | Catatan / Exit Criteria
ID
Checklist / Deliverable
Status
Catatan / Exit Criteria
COM-01 | Product catalog model | PROSES | Foundation Product/Plan/Capability/Offer sudah ada dari Web2 baseline.
COM-01
Product catalog model
PROSES
Foundation Product/Plan/Capability/Offer sudah ada dari Web2 baseline.
COM-02 | Public storefront | PROSES | Frontend foundation ada; production route verification belum lengkap.
COM-02
Public storefront
PROSES
Frontend foundation ada; production route verification belum lengkap.
COM-03 | Guest browsing | PROSES | Target PRD; verify actual production behavior.
COM-03
Guest browsing
PROSES
Target PRD; verify actual production behavior.
COM-04 | Telegram connect/login request | BELUM | Customer authentication tanpa password belum selesai.
COM-04
Telegram connect/login request
BELUM
Customer authentication tanpa password belum selesai.
COM-05 | Customer portal | BELUM | Dashboard, purchases, subscriptions, orders, payments, support.
COM-05
Customer portal
BELUM
Dashboard, purchases, subscriptions, orders, payments, support.
COM-06 | Order model | BELUM | Pisahkan intent/order dari payment transaction.
COM-06
Order model
BELUM
Pisahkan intent/order dari payment transaction.
COM-07 | Payment model/gateway abstraction | BELUM | Siapkan provider-neutral interface sebelum provider production.
COM-07
Payment model/gateway abstraction
BELUM
Siapkan provider-neutral interface sebelum provider production.
COM-08 | Duitku/payment gateway onboarding | BELUM | Domain sekarang sudah tersedia; lanjut sesuai requirement merchant.
COM-08
Duitku/payment gateway onboarding
BELUM
Domain sekarang sudah tersedia; lanjut sesuai requirement merchant.
COM-09 | Webhook verification/idempotency | BELUM | Wajib sebelum live payment.
COM-09
Webhook verification/idempotency
BELUM
Wajib sebelum live payment.
COM-10 | Checkout lifecycle | BELUM | Offer → order → gateway → paid → entitlement/delivery.
COM-10
Checkout lifecycle
BELUM
Offer → order → gateway → paid → entitlement/delivery.
COM-11 | Refund/cancel/expire lifecycle | BELUM | Definisikan state machine dan audit.
COM-11
Refund/cancel/expire lifecycle
BELUM
Definisikan state machine dan audit.
COM-12 | Rental subscription | DEFERRED | Setelah checkout/payment/customer identity stabil.
COM-12
Rental subscription
DEFERRED
Setelah checkout/payment/customer identity stabil.
COM-13 | Source purchase & delivery | DEFERRED | Setelah commerce domain matang.
COM-13
Source purchase & delivery
DEFERRED
Setelah commerce domain matang.
14. Payment Bot Product Model — BASIC / PRO / ULTIMATE
ID | Checklist / Deliverable | Status | Catatan / Exit Criteria
ID
Checklist / Deliverable
Status
Catatan / Exit Criteria
PROD-01 | Product → Plan → Capability → Offer hierarchy | PROSES | Model foundation ada.
PROD-01
Product → Plan → Capability → Offer hierarchy
PROSES
Model foundation ada.
PROD-02 | BASIC / PRO / ULTIMATE capability matrix | BELUM | Tentukan final feature matrix data-driven.
PROD-02
BASIC / PRO / ULTIMATE capability matrix
BELUM
Tentukan final feature matrix data-driven.
PROD-03 | Rental offers | BELUM | Harga/durasi/renewal belum final.
PROD-03
Rental offers
BELUM
Harga/durasi/renewal belum final.
PROD-04 | Source-code purchase offers | BELUM | Versioning/delivery/license belum final.
PROD-04
Source-code purchase offers
BELUM
Versioning/delivery/license belum final.
PROD-05 | No hardcoded plan-name logic | PROSES | Prinsip sudah ditetapkan; audit tiap fitur baru.
PROD-05
No hardcoded plan-name logic
PROSES
Prinsip sudah ditetapkan; audit tiap fitur baru.
PROD-06 | Demo dashboard dummy data | BELUM | Pisahkan jelas dari production data/actions.
PROD-06
Demo dashboard dummy data
BELUM
Pisahkan jelas dari production data/actions.
15. Media Bot — Deferred Project Checklist
ID | Checklist / Deliverable | Status | Catatan / Exit Criteria
ID
Checklist / Deliverable
Status
Catatan / Exit Criteria
MB-01 | Modular pyTelegramBotAPI project structure | PROSES | Baseline project/requirements sudah pernah dirancang.
MB-01
Modular pyTelegramBotAPI project structure
PROSES
Baseline project/requirements sudah pernah dirancang.
MB-02 | Deep-link media sharing | PROSES | Requirement jelas; production platform integration belum dikerjakan.
MB-02
Deep-link media sharing
PROSES
Requirement jelas; production platform integration belum dikerjakan.
MB-03 | Force join promo/channel post | PROSES | Requirement detail sudah didefinisikan.
MB-03
Force join promo/channel post
PROSES
Requirement detail sudah didefinisikan.
MB-04 | Media CRUD + categories | PROSES | Requirement detail sudah didefinisikan.
MB-04
Media CRUD + categories
PROSES
Requirement detail sudah didefinisikan.
MB-05 | Auto post channel | PROSES | Requirement detail sudah didefinisikan.
MB-05
Auto post channel
PROSES
Requirement detail sudah didefinisikan.
MB-06 | Click statistics | PROSES | Requirement ada.
MB-06
Click statistics
PROSES
Requirement ada.
MB-07 | Broadcast | PROSES | Requirement ada.
MB-07
Broadcast
PROSES
Requirement ada.
MB-08 | Auto delete scheduler | PROSES | APScheduler baseline pernah digunakan.
MB-08
Auto delete scheduler
PROSES
APScheduler baseline pernah digunakan.
MB-09 | Caption CRUD + placeholders + premium emoji | PROSES | UX/behavior requirement sudah detail.
MB-09
Caption CRUD + placeholders + premium emoji
PROSES
UX/behavior requirement sudah detail.
MB-10 | Shared PostgreSQL / Web control-plane integration | DEFERRED | Mulai setelah Payment P1 selesai dan stabil.
MB-10
Shared PostgreSQL / Web control-plane integration
DEFERRED
Mulai setelah Payment P1 selesai dan stabil.
MB-11 | Production migration/cutover | DEFERRED | Belum masuk fase.
MB-11
Production migration/cutover
DEFERRED
Belum masuk fase.
16. Support / PM Admin / Notification Bot
ID | Checklist / Deliverable | Status | Catatan / Exit Criteria
ID
Checklist / Deliverable
Status
Catatan / Exit Criteria
SUP-01 | Support ticket bot baseline | PROSES | Admin dashboard + user message requirement sudah ada.
SUP-01
Support ticket bot baseline
PROSES
Admin dashboard + user message requirement sudah ada.
SUP-02 | Minimal notification policy | PROSES | Requirement: notifikasi hanya pesan baru, dashboard untuk detail.
SUP-02
Minimal notification policy
PROSES
Requirement: notifikasi hanya pesan baru, dashboard untuk detail.
SUP-03 | Unified support tickets in Web | PROSES | Legacy payment_support_tickets sudah ada; productized workflow belum selesai.
SUP-03
Unified support tickets in Web
PROSES
Legacy payment_support_tickets sudah ada; productized workflow belum selesai.
SUP-04 | Admin reply/close workflow | BELUM | Butuh API/UI + Telegram send workflow.
SUP-04
Admin reply/close workflow
BELUM
Butuh API/UI + Telegram send workflow.
SUP-05 | PM admin unified messaging | DEFERRED | Gabungkan setelah support domain stabil.
SUP-05
PM admin unified messaging
DEFERRED
Gabungkan setelah support domain stabil.
17. Owner Inventory, Accounts & Company Access
ID | Checklist / Deliverable | Status | Catatan / Exit Criteria
ID
Checklist / Deliverable
Status
Catatan / Exit Criteria
INV-01 | Owner-only asset inventory | PROSES | Spreadsheet/inventory concept sudah dibuat sebelumnya; teruskan sebagai owner-only source.
INV-01
Owner-only asset inventory
PROSES
Spreadsheet/inventory concept sudah dibuat sebelumnya; teruskan sebagai owner-only source.
INV-02 | Email/account/Telegram/X inventory | PROSES | Data aset perlu terstruktur: account, purpose, recovery, 2FA status, owner.
INV-02
Email/account/Telegram/X inventory
PROSES
Data aset perlu terstruktur: account, purpose, recovery, 2FA status, owner.
INV-03 | Password manager / secure notes | PROSES | Jangan menyimpan secret di repo/project docs.
INV-03
Password manager / secure notes
PROSES
Jangan menyimpan secret di repo/project docs.
INV-04 | Company email/domain identity | BELUM | Sekarang domain sudah aktif; email bisnis bisa dibuat setelah kebutuhan jelas.
INV-04
Company email/domain identity
BELUM
Sekarang domain sudah aktif; email bisnis bisa dibuat setelah kebutuhan jelas.
INV-05 | Access matrix owner/admin/dev/support | BELUM | Dokumentasikan least privilege sebelum menambah anggota tim.
INV-05
Access matrix owner/admin/dev/support
BELUM
Dokumentasikan least privilege sebelum menambah anggota tim.
INV-06 | Recovery codes offline backup | BELUM | Simpan offline/owner-only.
INV-06
Recovery codes offline backup
BELUM
Simpan offline/owner-only.
18. Immediate Next Actions — Urutan Paling Disarankan
ID | Checklist / Deliverable | Status | Catatan / Exit Criteria
ID
Checklist / Deliverable
Status
Catatan / Exit Criteria
NEXT-01 | Stability window Payment PostgreSQL | PROSES | Pantau 24–72 jam: bot responses, transaction writes, DB growth, logs.
NEXT-01
Stability window Payment PostgreSQL
PROSES
Pantau 24–72 jam: bot responses, transaction writes, DB growth, logs.
NEXT-02 | Automated PostgreSQL backup + retention | BELUM | Kerjakan paling awal sesi berikutnya.
NEXT-02
Automated PostgreSQL backup + retention
BELUM
Kerjakan paling awal sesi berikutnya.
NEXT-03 | Off-server backup + restore drill | BELUM | Baru setelah ini rollback posture dianggap mature.
NEXT-03
Off-server backup + restore drill
BELUM
Baru setelah ini rollback posture dianggap mature.
NEXT-04 | Final PM2 rename/cleanup | BELUM | Rename payment-bot-pg → payment-bot setelah stability window.
NEXT-04
Final PM2 rename/cleanup
BELUM
Rename payment-bot-pg → payment-bot setelah stability window.
NEXT-05 | Create immutable production release tags | BELUM | Tag Web + Payment commit yang benar-benar deployed.
NEXT-05
Create immutable production release tags
BELUM
Tag Web + Payment commit yang benar-benar deployed.
NEXT-06 | Merge production-ready branches to main | BELUM | Setelah smoke/stability pass.
NEXT-06
Merge production-ready branches to main
BELUM
Setelah smoke/stability pass.
NEXT-07 | Production smoke suite Web routes | BELUM | Login, dashboard, payment pages, logout, 404, mobile.
NEXT-07
Production smoke suite Web routes
BELUM
Login, dashboard, payment pages, logout, 404, mobile.
NEXT-08 | Security hardening VPS/Web | BELUM | SSH key, UFW, login rate-limit, headers.
NEXT-08
Security hardening VPS/Web
BELUM
SSH key, UFW, login rate-limit, headers.
NEXT-09 | Monitoring / uptime alert | BELUM | Domain, API, bot heartbeat, DB backup.
NEXT-09
Monitoring / uptime alert
BELUM
Domain, API, bot heartbeat, DB backup.
NEXT-10 | Resume commerce/payment gateway | BELUM | Setelah P1 operational hardening clear.
NEXT-10
Resume commerce/payment gateway
BELUM
Setelah P1 operational hardening clear.
19. Temporary “Do Not Touch” List
Jangan hapus /root/payment/refactor-bot dulu.
Jangan hapus final SQLite cutover snapshot/runtime archive dulu.
Jangan membuka PostgreSQL port 5432 ke internet.
Jangan menaruh TOKEN, password DB, password owner, 2FA/recovery code di GitHub atau dokumen project.
Jangan menjalankan npm audit fix --force pada production tanpa review.
Jangan reboot VPS hanya untuk update OS sebelum maintenance window dan backup diverifikasi.
Jangan aktifkan Web Telegram live execution/membership worker tanpa controlled smoke dan expected bot identity guard.
Jangan mulai Media Bot integration besar sebelum backup/monitoring/payment operational hardening selesai.
20. Definition of Done per Major Phase
ID | Checklist / Deliverable | Status | Catatan / Exit Criteria
ID
Checklist / Deliverable
Status
Catatan / Exit Criteria
DOD-PAY | Payment Migration Operational Done | PROSES | PG live + bot stable 24–72h + backups automated + restore drill + PM2 cleanup/tag.
DOD-PAY
Payment Migration Operational Done
PROSES
PG live + bot stable 24–72h + backups automated + restore drill + PM2 cleanup/tag.
DOD-WEB | Web Management Operational Done | PROSES | Domain/HTTPS/API/frontend/login DONE; tambah route regression, monitoring, security hardening.
DOD-WEB
Web Management Operational Done
PROSES
Domain/HTTPS/API/frontend/login DONE; tambah route regression, monitoring, security hardening.
DOD-COM | Commerce v1 Done | BELUM | Customer identity + order/payment + gateway webhook + paid entitlement + audit + failure recovery.
DOD-COM
Commerce v1 Done
BELUM
Customer identity + order/payment + gateway webhook + paid entitlement + audit + failure recovery.
DOD-MEDIA | Media Bot Platform Done | BELUM | Shared DB/control-plane + all media features + staging E2E + production cutover + rollback.
DOD-MEDIA
Media Bot Platform Done
BELUM
Shared DB/control-plane + all media features + staging E2E + production cutover + rollback.
DOD-OPS | Operations Mature Enough | BELUM | Backup, restore drill, monitoring, runbook, release manifest, access policy.
DOD-OPS
Operations Mature Enough
BELUM
Backup, restore drill, monitoring, runbook, release manifest, access policy.
21. Master Roadmap — Fase Besar
ID | Checklist / Deliverable | Status | Catatan / Exit Criteria
ID
Checklist / Deliverable
Status
Catatan / Exit Criteria
PH-0 | Existing Payment business stabilization | DONE | Production bot tetap melayani user selama migration.
PH-0
Existing Payment business stabilization
DONE
Production bot tetap melayani user selama migration.
PH-1 | Payment SQLite → PostgreSQL + Web production | DONE | Core migration dan production deployment berhasil.
PH-1
Payment SQLite → PostgreSQL + Web production
DONE
Core migration dan production deployment berhasil.
PH-1B | Operational hardening | PROSES | Backup, monitoring, security, PM2 finalization, release tagging.
PH-1B
Operational hardening
PROSES
Backup, monitoring, security, PM2 finalization, release tagging.
PH-2 | Commerce foundation | BELUM | Customer identity, order/payment domain, gateway, checkout.
PH-2
Commerce foundation
BELUM
Customer identity, order/payment domain, gateway, checkout.
PH-3 | Customer Portal + rental/source delivery | BELUM | Subscriptions, BotInstance, purchases, delivery.
PH-3
Customer Portal + rental/source delivery
BELUM
Subscriptions, BotInstance, purchases, delivery.
PH-4 | Media Bot integration | DEFERRED | Shared platform setelah Payment/Commerce stabil.
PH-4
Media Bot integration
DEFERRED
Shared platform setelah Payment/Commerce stabil.
PH-5 | Support/notification unified operations | DEFERRED | Consolidate support/PM workflows.
PH-5
Support/notification unified operations
DEFERRED
Consolidate support/PM workflows.
PH-6 | Team-scale access and automation | DEFERRED | CI/CD, roles, access matrix, more infra as business grows.
PH-6
Team-scale access and automation
DEFERRED
CI/CD, roles, access matrix, more infra as business grows.
22. Production Daily/Weekly Mini Checklist
ID | Checklist / Deliverable | Status | Catatan / Exit Criteria
ID
Checklist / Deliverable
Status
Catatan / Exit Criteria
DAY-01 | pm2 list: semua expected process online | BELUM | Daily quick check sampai monitoring otomatis tersedia.
DAY-01
pm2 list: semua expected process online
BELUM
Daily quick check sampai monitoring otomatis tersedia.
DAY-02 | Check payment-bot-pg error log | BELUM | Cari traceback/restart/recovery anomalies.
DAY-02
Check payment-bot-pg error log
BELUM
Cari traceback/restart/recovery anomalies.
DAY-03 | Check /api/v1/health | BELUM | Harus status ok + database ok.
DAY-03
Check /api/v1/health
BELUM
Harus status ok + database ok.
DAY-04 | Check disk + memory + swap | BELUM | df -h, free -h.
DAY-04
Check disk + memory + swap
BELUM
df -h, free -h.
DAY-05 | Check PostgreSQL backup result | BELUM | Setelah automation dibuat.
DAY-05
Check PostgreSQL backup result
BELUM
Setelah automation dibuat.
WEEK-01 | Review transaction/user growth | BELUM | Pastikan counts logical.
WEEK-01
Review transaction/user growth
BELUM
Pastikan counts logical.
WEEK-02 | Review PM2/Nginx/PostgreSQL logs | BELUM | Trim/rotate bila perlu.
WEEK-02
Review PM2/Nginx/PostgreSQL logs
BELUM
Trim/rotate bila perlu.
WEEK-03 | Test one rollback/restore procedure in isolated env | BELUM | Jangan latihan pada live DB.
WEEK-03
Test one rollback/restore procedure in isolated env
BELUM
Jangan latihan pada live DB.
23. Quick Reference — Lokasi & Runtime Production
Payment PostgreSQL runtime | /root/viralinmas/payment-next
Payment PostgreSQL runtime
/root/viralinmas/payment-next
Web monorepo deploy | /root/viralinmas/web
Web monorepo deploy
/root/viralinmas/web
Web backend | /root/viralinmas/web/backend
Web backend
/root/viralinmas/web/backend
Web frontend | /root/viralinmas/web/frontend
Web frontend
/root/viralinmas/web/frontend
Shared protected files | /root/viralinmas/shared
Shared protected files
/root/viralinmas/shared
Cutover backups | /root/viralinmas/backups/final-cutover-* (latest pointer in LAST_CUTOVER_BACKUP)
Cutover backups
/root/viralinmas/backups/final-cutover-* (latest pointer in LAST_CUTOVER_BACKUP)
Legacy Payment runtime | /root/payment/refactor-bot
Legacy Payment runtime
/root/payment/refactor-bot
Legacy PM2 process | payment-bot — stopped, retained for rollback
Legacy PM2 process
payment-bot — stopped, retained for rollback
New Payment PM2 process | payment-bot-pg — online; rename later after stability window
New Payment PM2 process
payment-bot-pg — online; rename later after stability window
API PM2 process | viralinmas-api
API PM2 process
viralinmas-api
Frontend PM2 process | viralinmas-web
Frontend PM2 process
viralinmas-web
PostgreSQL | 127.0.0.1:5432 / viralinmas_prod
PostgreSQL
127.0.0.1:5432 / viralinmas_prod
Production domain | https://viralinmas.biz.id
Production domain
https://viralinmas.biz.id
24. Owner Sign-off Checklist
ID | Checklist / Deliverable | Status | Catatan / Exit Criteria
ID
Checklist / Deliverable
Status
Catatan / Exit Criteria
OWN-01 | Saya dapat membuka https://viralinmas.biz.id | DONE | Production domain accessible.
OWN-01
Saya dapat membuka https://viralinmas.biz.id
DONE
Production domain accessible.
OWN-02 | Saya dapat login sebagai owner | DONE | Login berhasil.
OWN-02
Saya dapat login sebagai owner
DONE
Login berhasil.
OWN-03 | Payment Bot masih merespons Telegram | DONE | Production runtime PostgreSQL sudah hidup.
OWN-03
Payment Bot masih merespons Telegram
DONE
Production runtime PostgreSQL sudah hidup.
OWN-04 | Data lama tetap ada setelah migration | DONE | Reconciliation baseline cocok.
OWN-04
Data lama tetap ada setelah migration
DONE
Reconciliation baseline cocok.
OWN-05 | Saya tahu rollback masih tersedia | DONE | Old runtime + final backup retained.
OWN-05
Saya tahu rollback masih tersedia
DONE
Old runtime + final backup retained.
OWN-06 | Saya belum menghapus legacy runtime/backup | DONE | Pertahankan sampai stability + restore drill.
OWN-06
Saya belum menghapus legacy runtime/backup
DONE
Pertahankan sampai stability + restore drill.
OWN-07 | Automated backup & monitoring sudah aktif | BELUM | Next operational priority.
OWN-07
Automated backup & monitoring sudah aktif
BELUM
Next operational priority.
OWN-08 | Production release tags/main merge sudah final | BELUM | Kerjakan setelah stability window.
OWN-08
Production release tags/main merge sudah final
BELUM
Kerjakan setelah stability window.
Rekomendasi:  Checkpoint 2026-09-07: migration paling berisiko sudah selesai. Fokus berikutnya bukan menambah fitur sebanyak mungkin, tetapi membuat backup/monitoring/security/release state cukup kuat agar production mudah dirawat oleh solo developer.
Rekomendasi: Checkpoint 2026-09-07: migration paling berisiko sudah selesai. Fokus berikutnya bukan menambah fitur sebanyak mungkin, tetapi membuat backup/monitoring/security/release state cukup kuat agar production mudah dirawat oleh solo developer.
