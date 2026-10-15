> **WEB lama adalah referensi dan sistem yang masih beroperasi.** Pengembangan refactor dilakukan di `faiqulhikam07/viralinmas-web-next`. Rencana/riset lama di bawah bukan izin migrasi. Audit terminal VPS 2026-10-16 ada di repo OPS `docs/OPERATIONS.md`. Notion diparkir, GitHub pusat task teknis.

# WEB — START HERE

Repo: `faiqulhikam07/viralinmas-web`  
Local root: `C:\dev-vir\viralinmas-web`

## Clone / bootstrap lokal

Jika repo belum ada di PC/warnet:

```powershell
Set-Location C:\dev-vir
git clone https://github.com/faiqulhikam07/viralinmas-web.git viralinmas-web
Set-Location .\viralinmas-web
git switch main
git pull --ff-only origin main
git status -sb
```

Jika folder `C:\dev-vir\viralinmas-web` sudah ada, **jangan clone ulang**. Verifikasi remote/branch/worktree existing dulu dan jangan menimpa WIP.

## Siapa baca apa

- **OWNER:** pantau portfolio/fitur/task terutama lewat Notion; untuk setup PC/warnet, dependency, executor, Git mode, dan workflow lintas project gunakan `OWNER_HANDBOOK.md`.
- **GPT/Agent WEB:** baca `AGENTS.md` → file ini → `CURRENT_TASK.md` + checklist/PRD yang relevan. Buka DESIGN/ARCHITECTURE/deploy/audit hanya sesuai impact task.
- Jangan membaca seluruh archive/audit/history lama sebagai startup rutin. Itu evidence historis, bukan current authority.

## Baca ini dulu

- Task execution/status → `CURRENT_TASK.md`
- Product/domain map → `prd/VIRALINMAS_MASTER_CHECKLIST.md`
- Product contract/detail → `prd/VIRALINMAS_MASTER_PRD.md`
- Owner handbook lintas VIRALINMAS / setup PC-warnet → `OWNER_HANDBOOK.md`
- Design/UI → `design/DESIGN.md`
- Architecture → `architecture/ARCHITECTURE.md`
- Dependency manifests → `../backend/requirements.txt` dan `../frontend/package.json`
- Docs lain → ikuti canonical docs yang dirujuk dari owner map dan repo source.

## Workflow task

1. OWNER memberi arah/task singkat atau cukup meminta lanjut WEB.
2. GPT Chat cek latest `main` + Master Checklist/PRD + `CURRENT_TASK.md`. Bila tidak ada task executable, orchestrator boleh memilih **existing PLAN scope** yang paling ready; ID domain baru tetap OWNER-only.
3. Task dirapikan dengan Master Checklist ID/domain, scope lock, dependency, guardrail, dan acceptance; Notion ↔ GitHub disamakan.
4. Executor mengubah `BELUM → PROSES`, mengerjakan scope, menjalankan tests, melakukan impact-based docs/dependency sync, lalu commit/merge/push `main`.
5. Source-complete implementation task → `DONE` tanpa menunggu manual validation yang bukan acceptance task. Blocker nyata → `BLOCKED`.
6. Untuk task yang tujuan utamanya staging/browser/pre-deploy QA, validation tersebut memang acceptance dan task belum DONE sebelum evidence selesai.
7. Same-scope finding membuka task lama; requirement/flow baru memakai task baru.

Task status: `BELUM / PROSES / BLOCKED / PARKIR / DONE`. Master Checklist tetap memakai status OWNER `DONE / PLAN / PARKIR`. Task ID memakai `VIR-WEB-###`; domain memakai existing ID seperti `AUTH-*`, `COM-*`, `OPS-*`.

Default Git mode = **AGENT-AUTO**. Untuk pekerjaan substantive di warnet/PC tidak stabil, gunakan task branch + push checkpoint lebih awal; merge `main` hanya setelah required automated acceptance PASS. OWNER dapat override ke **OWNER-MANUAL**. PR hanya bila OWNER meminta/GitHub memaksa.

## VPS

Default runtime target is **STAGING**. Production is touched only when OWNER explicitly says production. Use WEB's isolated staging runtime/data and only OWNER-provided staging resources; never substitute production or sibling-repo resources.

Agent tidak mengoperasikan VPS. GPT Chat menyiapkan command block sesuai VPS rules/state; OWNER menjalankan dan mengirim output kembali. Production tetap perlu izin eksplisit.

### VPS 4 GB baru — laporan OWNER 2026-10-15 (snapshot operasional)

> Ini peta target **VPS baru**, bukan bukti otomatis semua layanan sehat atau izin deployment. Cek kondisi live sebelum tindakan. Lokasi `/root/viralinmas/` dalam catatan lama adalah **VPS lama**, bukan production target baru.

- **Host baru:** Ubuntu 24.04, IP publik `43.133.133.7`. Source/runtime production bot: `/srv/viralinmas/production/{payment,media,menfess}/`; pengelola proses **PM2 root** (`payment-bot`, `media-bot`, `menfess-bot`), terakhir dilaporkan online. Status reboot/autostart dan health fungsi eksternal perlu bukti terpisah.
- **Staging bot biasa:** `/srv/viralinmas/staging/{payment,media,menfess}/` (masing-masing lingkungan, DB, token, sesi dan worker terisolasi). Direktori tersedia tidak berarti staging sudah terpasang/aktif.
- **Database shared production:** PostgreSQL lokal `viralinmas_prod` untuk kontrak PAYMENT/MEDIA. Jangan hubungkan staging atau WEB baru sebagai penulis tanpa izin dan ownership/idempotency yang jelas.
- **9router:** runtime `/srv/viralinmas/runtime/node-v22.23.2/`, state `/srv/viralinmas/data/9router/`, backend hanya `127.0.0.1:20128`, Nginx HTTPS `https://router.viralinmas.biz.id` dengan Basic Auth terpisah. Jangan menaruh login, kunci, token, atau isi konfigurasi privat di repo. Jangan membuka port backend 20128 ke internet.
- **OPS pengecualian:** source offline sudah dikloning di `/srv/viralinmas/staging/ops`, tetapi entrypoint runtime STAGING yang dipatok kode adalah `/opt/viralinmas-ops-staging` dengan state `/var/lib/viralinmas-ops-staging-*` dan systemd terpisah. **OPS staging bot dan audit writer teramati aktif pada audit terminal OWNER 2026-10-16**; jangan menjalankan dua poller Telegram menggunakan bot/token yang sama.
- **Reverse proxy/DNS:** hanya domain `router.viralinmas.biz.id` yang dilaporkan aktif di host baru. Status dan dependensi `api.viralinmas.biz.id` pada VPS lama belum dipastikan; jangan hapus/pindah DNS tanpa audit webhook/dependency. WEB/Netlify tetap perubahan terpisah.
- **Backup:** jangan mengklaim semua backup sudah restorable. Arsip OPS STAGING lama sudah dipindahkan terenkripsi ke host baru dan lolos checksum/dekripsi/tar-read, tetapi verifikasi rantai audit dan restore live **belum selesai**. Jangan menghapus arsip/host lama sampai recovery diverifikasi.
- **Batas eksekusi:** GitHub `main` tidak otomatis sama dengan SHA deployment. Agent hanya mengubah source/docs yang diizinkan; OWNER menjalankan command VPS. Default tindakan runtime **STAGING**; perubahan production butuh persetujuan OWNER terpisah. Jangan memakai `pm2 restart all`, berbagi env/DB production-staging, menghapus state, atau restart lintas bot.

**WEB:** deployment backend/frontend WEB pada VPS 4 GB **belum diverifikasi**. Jangan menganggap checkout WEB di server, API domain lama, atau shared PostgreSQL otomatis siap; refactor WEB NEXT tetap terpisah dari WEB lama. Periksa kontrak checkout/auth/entitlement/payment, endpoint `api.viralinmas.biz.id`, target Netlify/frontend dan ownership penulisan data sebelum rancangan staging baru. Jangan memindahkan DNS, mematikan WEB lama atau mengaktifkan dua backend penulis tanpa persetujuan OWNER.

Jika Notion ↔ GitHub konflik: **TASK CONFLICT — OWNER DECISION REQUIRED**.
