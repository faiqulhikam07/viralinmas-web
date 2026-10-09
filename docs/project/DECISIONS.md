# DECISIONS

Keputusan yang sudah dikunci. File ini bukan changelog — hanya keputusan.

---

## 2026-10-09 — Default AGENT-AUTO, executor-neutral prompt, dan runner ladder

Keputusan OWNER terbaru:

- Default Git mode VIRALINMAS = **AGENT-AUTO**. Executor boleh branch/commit/push/merge sesuai guardrail repo setelah required automated acceptance PASS.
- Pada warnet/PC tidak stabil, task branch + push checkpoint lebih awal dianjurkan agar WIP tidak hilang saat PC restart.
- OWNER dapat override per task ke **OWNER-MANUAL** dengan instruksi seperti `git manual` / `saya cek dulu`; pada mode itu executor tidak melakukan Git mutation final.
- Prompt task harus **executor-neutral**; Kilo/Work/Codex/Copilot/Claude/Antigravity adalah routing, bukan format task yang berbeda.
- Testing mengikuti runner ladder: executor saat ini → runner lain bila perlu → VPS STAGING exact candidate SHA hanya jika masih perlu atau acceptance runtime-specific. GitHub Actions opsional, bukan runner wajib.
- Jika kondisi device belum jelas dan memengaruhi routing, GPT bertanya sekali **HP-only atau ada PC/warnet?**
- GitHub tetap technical source of truth; Notion readable OWNER mirror. Product Area ID/Task ID dan nama task aktif disinkronkan.
- Repo WEB menjadi rumah **`docs/OWNER_HANDBOOK.md`** untuk setup PC/warnet + workflow owner lintas project. Tool-owner/chat-context lama disupersede dan history tetap tersedia di Git.
- Keputusan ini **supersede** workflow owner-only Git/pause/model-routing lama untuk pekerjaan source normal. Production/VPS destructive mutation tetap explicit OWNER permission.

---

## 2026-10-04 — Final Auth closeout (`AUTH-003` s.d. `AUTH-011`)

Keputusan/keadaan yang dikunci pada checkpoint akhir fase Auth/Security Web:

- `AUTH-003` s.d. `AUTH-011` **DONE pada level code + automated verification**.
  `docs/TASK.md` dihapus; tidak ada active task Auth yang tersisa.
- **Redundant unique constraint dibuang lewat migration, bukan lewat metadata.**
  `5e6f708192a3` membuat `UNIQUE (token_hash)` table-level sekaligus unique index
  `ix_admin_auth_tokens_token_hash` pada kolom yang sama, sementara model hanya
  mendeklarasikan `unique=True, index=True` yang di-render SQLAlchemy sebagai unique
  index. Migration `7a8b9c0d1e2f` menghapus constraint yang redundant itu; uniqueness
  tetap ditegakkan unique index, dan downgrade recreate constraint secara utuh.
  Preseden repo: `019c24190698_align_catalog_unique_metadata`. Migration/column/data
  lain tidak disentuh.
- **Coverage matrix `AUTH-010` harus self-verifying.** `COVERED_MUTATIONS` di
  `backend/tests/test_sensitive_reauth_coverage.py` dibandingkan dengan router
  sungguhan: `test_covered_matrix_matches_every_guarded_route` mencari setiap handler
  yang memanggil `require_fresh_owner_password()` dan gagal bila kedua set menyimpang
  di arah mana pun atau jumlahnya berubah. Guarded surface terkunci di **61** endpoint,
  dan `POST /payment/talents` create yang terlewat dari matrix ikut ditambahkan.
- **Tidak boleh ada covered endpoint tanpa UI proof.** Backend sudah mewajibkan
  `owner_password` sejak WEB-AUTH-02/09, tetapi enam payment admin page (broadcast
  templates, channels, package management, promos, talents, VS config) belum mengirim
  proof sehingga form-nya gagal `422`/`403`. Semuanya kini prompt
  `Password OWNER saat ini`, disable aksi saat kosong, dan mengosongkan field setelah
  percobaan — mengikuti pola 25 halaman admin lain. Total covered UI surface: 25 halaman.
- **`operations` write API tetap OWNER-only + audited tanpa fresh re-auth** sebagai
  intentional non-candidate: service layer yang sama dipakai collector non-interaktif
  `scripts/run_operations_checks.py` dan Monitor Bot `/ack`. Provider webhook, customer
  portal auth flow, dan self-service logout/session revoke juga non-candidate.
- **Rollout verified-email OWNER login tetap berupa flag operator.**
  `AUTH_OWNER_EMAIL_LOGIN_ENFORCED` default `false` agar OWNER production yang sudah ada
  bisa memasang dan memverifikasi email lebih dulu; production deployment/mutation tetap
  PARKED.
- **Temuan di luar Auth dicatat, tidak diperbaiki di slice ini:** `alembic downgrade base`
  meninggalkan empat PostgreSQL ENUM type karena fungsi downgrade-nya tidak men-drop
  type, sehingga siklus `downgrade base → upgrade head` gagal. Pre-existing, tidak terkait
  Auth, follow-up Payment/ops.
- Manual verification yang benar-benar tidak dapat diotomasi diserahkan satu kali pada
  checkpoint ini: delivery email auth sungguhan, rollout flag production, dan konfirmasi
  browser untuk enam payment page yang baru dikonversi.

---

## 2026-10-03 — Standing authorization penyelesaian Auth/Security

Keputusan owner terbaru untuk fase Auth/Security Web:

- Setiap task tetap dibuat pada **branch task non-main**.
- GPT Chat/agent yang sudah diberi izin GitHub boleh mengerjakan source, test, docs, commit, push, dan setelah automated gate PASS melakukan fast-forward merge branch task ke `main` **tanpa meminta approval merge ulang per branch** selama scope tetap Auth/Security yang sudah disepakati.
- Branch yang gagal test/CI, ambigu, memperlebar scope, atau memerlukan keputusan produk/security baru tidak boleh otomatis di-merge.
- Pekerjaan dilanjutkan sampai seluruh checklist Auth selesai pada level code + automated verification yang tersedia.
- Manual test owner tidak menjadi gate per batch Auth. Seluruh manual verification yang benar-benar tidak dapat diotomasi dikumpulkan pada checkpoint akhir Auth.
- Production deploy/migration, live provider/email action, VPS mutation, tag/release, force-push/rewrite history, dan destructive action tetap memerlukan persetujuan owner eksplisit.
- Setelah Auth selesai, standing authorization merge ini tidak otomatis berlaku untuk domain lain kecuali owner memperluasnya.

---

## 2026-10-02 — Branch-only workflow, password handling, dan Auth checkpoint

Keputusan owner terbaru yang meng-overwrite keputusan workflow lama bila konflik:

- Workflow Git aktif: **branch task → test/CI → owner approve → merge main**.
- PR tidak wajib. Jangan membuat PR kecuali owner meminta.
- GPT Chat/agent yang sudah diberi izin GitHub boleh membuat, mengubah, commit, dan push branch task **non-main** selama scope masih sesuai task yang owner izinkan.
- Merge/update `main`, tag/release, force-push/rewrite history, production deploy/migration, live provider action, dan destructive action tetap membutuhkan persetujuan owner eksplisit.
- `WEB-AUTH-01`, `WEB-AUTH-02`, dan `WEB-AUTH-03` sudah berada di `main`; `AUTH-008` dan `AUTH-010` tetap bersifat PARTIAL/PROSES di level platform karena baru beberapa surface yang dicakup.

Password/credential policy:

- Credential DEV/test berbeda dari password OWNER untuk re-auth aplikasi.
- Untuk routine DEV/test, agent wajib inspect dulu, reuse resource DEV yang sehat, dan bila perlu provision resource/credential khusus DEV/test sendiri secara aman; jangan membuat owner berulang kali mengurus password/database/role/service/test identity.
- Secret DEV/test tidak boleh dicommit, ditulis ke docs, atau ditampilkan di report/chat; credential production tidak boleh dipakai untuk DEV.
- Password OWNER adalah secret dan tidak boleh disimpan di source, docs, audit log, screenshot, atau output.
- Aksi sensitif yang sudah dikontrak fresh re-auth wajib diverifikasi di backend dengan password OWNER; session aktif saja tidak menggantikan re-auth.
- Untuk flow anti-target-probing, fresh re-auth dilakukan sebelum target lookup.
- UI hanya menggunakan password OWNER untuk konfirmasi mutation sensitif yang sedang dilakukan dan harus membersihkan field setelah flow selesai/gagal sesuai implementasi.
- Dilarang membuat bypass/default/hardcoded password untuk melewati re-auth.
- Jangan mengklaim seluruh platform sudah terlindungi fresh re-auth atau granular permission; hanya surface yang benar-benar sudah diimplementasikan dan dites yang boleh diklaim.

---

## 2026-09-27 — Payment Web UX UI01–UI05 DONE LOCAL / Final QA PASS / HOLD

Keputusan/keadaan yang dikunci:

- Payment Web UX UI01–UI05 selesai dan final browser QA PASS (lokal, non-production):
  - UI01: dark operations shell, sidebar persistence, deep-link active visibility, OWNER menu stability, content-only loading, Payment dashboard.
  - UI02: Package Management, Promos, Membership Management, Rejoin.
  - UI03: Manual Sales, Manual Claims, Transactions, Payments, Orders, Support.
  - UI04: Broadcast, Broadcast Jobs, Channels, Settings, Talents, VS Config.
  - UI05: User detail, Package detail, final Payment consistency cleanup.
- Final QA baseline: 90/90 fresh-load, 84 client-side navigations, 1440/1024/390, dark+light, no body horizontal overflow, internal table scrolling verified, sidebar reset NO, white flash NO, shell teardown NO, JS exceptions 0, hydration errors 0.
- Coverage limitation: detail routes with no DEV records were not runtime-tested.
- Status lock (unless owner instruction supersedes):
  - WEB ↔ PAYMENT LOCAL INTEGRATION = DONE
  - PAYMENT BOT = DONE LOCAL / HOLD
  - PAYMENT WEB UX = DONE LOCAL
  - NEW PAYMENT FEATURES = HOLD
  - GENERAL WEB DEVELOPMENT = HOLD
- Production verification remains separate. Do not claim production UX/runtime validation.
- Next state: HOLD / awaiting owner-selected next domain. Technical Lead will choose next project/domain separately.

---

## 2026-09-26 — Web ↔ Payment Bot Local Integration DONE / HOLD

Keputusan/keadaan yang dikunci:

- Integrasi lokal Web ↔ Payment Bot DONE: promo quota parity, package
  guard parity, multi-package rejoin compatibility (`2dc8f44`), dan
  shared authority audit PASS tanpa code fix.
- Dalam mode shared PostgreSQL: `payment_settings` adalah satu baris
  singleton kanonis (dual UI untuk `maintenance_mode`); `payment_bot_admins`
  adalah baris bersama Bot-admin / Web-Talent; `payment_vs_configs` adalah
  konfigurasi bersama. Dual UI bukan double source of truth.
- Manual payment Payment Bot dan DOKU payment Web adalah kanal yang
  sengaja terpisah.
- General Web development HOLD per owner instruction. Payment Bot UX
  design adalah NEXT PHASE tanpa fungsionalitas baru.
- `PAYMENT_STORAGE_BACKEND` production UNVERIFIED di batch ini (.env
  tidak dibaca); jika production memakai `sqlite`, halaman manajemen Web
  tidak mengendalikan runtime state Bot.

---

## 2026-09-21 — Dedicated Platform/Login Bot untuk Customer Telegram Auth

Keputusan owner:

- Dedicated Platform/Login Bot menjadi runtime auth Telegram customer.
- Payment Bot bukan authority customer authentication platform.
- Web memiliki authority untuk Customer, challenge lifecycle, account-active
  policy, dan CustomerSession.
- Runtime Telegram hanya mengirim authoritative proof melalui contract
  server-to-server yang eksplisit.
- V1 proof Web menggunakan HMAC-SHA256 dengan timestamp dan durable replay
  protection.
- `telegram_user_id` adalah identity authority; username hanya mutable snapshot.

---

## 2026-09-20 — Workflow AI, pause state, dan model-routing authority

Keputusan:

- Workflow aktif: OWNER → GPT Chat (Technical Lead) menentukan batch +
  acceptance criteria + prompt → OWNER memilih executor/model → executor
  inspect/implement/test/report → GPT Chat review PASS/FIX/NEXT → setelah PASS
  GPT Chat memberi Git commands exact-path satu blok → OWNER menjalankan Git →
  lanjut hanya setelah keputusan owner.
- Owner adalah final authority dan memegang Git, production, deploy, serta
  destructive action. Executor tidak melakukan Git mutation.
- Portfolio saat ini **PAUSED / AWAIT OWNER INSTRUCTION**. Tidak ada task coding
  baru yang dipilih hanya untuk mengisi NEXT.
- Nama combo `vir-daily`, `vir-heavy`, dan `vir-heavy-max` boleh dipakai
  sebagai routing aid, tetapi tidak menentukan task dan owner bebas memilih
  executor/model lain.
- Exact provider/model combo hanya boleh berada di
  `docs/OWNER_HANDBOOK.md` + live executor/9Router configuration. `vir-daily` tetap
  `UNVERIFIED` sampai current config/state non-secret dapat dibuktikan.

Catatan: keputusan workflow Git pada 2026-10-02 dan standing Auth authorization 2026-10-03 supersede bagian owner-only Git mutation di atas untuk branch task yang sudah diizinkan; production tetap owner-only.

Referensi: `docs/OWNER_HANDBOOK.md` + live executor/9Router configuration.

---

## 2026-09-17 — Automated testing sebanyak mungkin, manual test owner terakhir

Keputusan:

- Owner bukan tester manual utama. Agent wajib membuktikan dengan automated
  test, mock/fake/dummy, disposable PostgreSQL, lint/build, browser automation
  bila tersedia.
- Manual test owner hanya jika benar-benar tidak bisa diotomasi; report wajib
  menulis `BUTUH TEST OWNER: YA` + alasan, selain itu `TIDAK`.
- Telegram live testing bukan gate rutin setiap batch sampai Web mendekati
  siap; gunakan mock/fake/offline/staging. Production tetap tidak boleh
  disentuh tanpa izin owner.

---

## 2026-09-17 — Owner memegang authority Git dan production

Keputusan:

- Git mutation (add/commit/push/merge/tag) dan production deployment tetap
  owner-only. GPT Chat boleh menyiapkan command Git dalam satu blok setelah
  review PASS, owner yang menjalankan.
- Kerja dilakukan per batch coherent (coding → audit → test → docs → owner Git
  checkpoint), bukan task kecil nanggung tanpa alasan teknis.

Catatan: untuk branch task non-main, bagian Git mutation di atas telah diperbarui oleh keputusan owner 2026-10-02 dan standing Auth authorization 2026-10-03. Production tetap owner-authorized.

---

## 2026-09-10 — Master PRD Menjadi Acuan Utama Platform

Keputusan:

`docs/prd/VIRALINMAS_MASTER_PRD.md` menjadi sumber utama arah produk, ruang lingkup, roadmap, dan arsitektur tingkat tinggi VIRALINMAS.

Alasan:

Project sudah berkembang dari migrasi Payment Bot menjadi rencana platform yang mencakup Web Control Plane, Public Website, Customer Portal, Rental Bot, Source Sale, Monitor Bot, Media Bot, Menfess, dan produk bot berikutnya.

---

## 2026-09-10 — Living Checklist Menjadi Acuan Progress

Keputusan:

`docs/prd/VIRALINMAS_MASTER_CHECKLIST.md` menjadi sumber utama status pekerjaan.

Status harus dibedakan menjadi:

- direncanakan;
- coded;
- automated tested;
- local smoke passed;
- staging passed;
- production verified.

Fitur tidak boleh dinyatakan selesai hanya karena source code sudah dibuat.

---

## 2026-09-10 — Bahasa Dokumentasi Utama

Keputusan:

Master PRD, Master Checklist, Current Task, dan audit batch menggunakan Bahasa Indonesia.

Istilah teknis, identifier code, endpoint, tabel database, nama class/function, command, serta terminology framework boleh tetap menggunakan Bahasa Inggris.

---

## 2026-09-10 — Struktur Dokumentasi

Dokumentasi aktif dikelompokkan menjadi:

- `docs/prd/`
- `docs/architecture/`
- `docs/design/`
- `docs/project/`
- `docs/audits/`

Dokumen lama atau superseded ditempatkan di:

- `docs/archive/legacy/`
- `docs/archive/superseded/`

Isi `docs/archive/` bukan source of truth aktif.

---

## 2026-09-10 — Payment Bot Tetap Menjadi Business Logic Baseline

Keputusan:

`payment-bot` tetap menjadi referensi final perilaku bisnis Payment Bot selama proses migrasi owner management ke `viralinmas-web`.

Snapshot repository Payment lama bersifat legacy/reference only, disimpan di
`_archive/`, dan tidak digunakan untuk pengembangan fitur baru.

---

## 2026-09-11 — Standard Nama Repository dan Runtime

Keputusan:

- project Web menggunakan nama `viralinmas-web`;
- canonical Payment menggunakan nama `payment-bot`;
- Media Bot kelak menggunakan nama `media-bot` setelah source tersedia;
- bot berikutnya mengikuti pola `<nama>-bot`;
- nama legacy hanya boleh muncul sebagai history, current remote sementara, atau
  current VPS path sebelum migrasi terkontrol.

Status:

Normalisasi folder lokal selesai. Rename/transfer GitHub dan rename path VPS
belum dilakukan; keduanya memerlukan checkpoint owner terpisah.
