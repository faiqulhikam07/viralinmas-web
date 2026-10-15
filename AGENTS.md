# WEB — Agent Rules

Repo: `faiqulhikam07/viralinmas-web`

## Authority dan cara bekerja

1. Instruksi OWNER terbaru yang jelas.
2. File ini dan `docs/START_HERE.md`.
3. `docs/CURRENT_TASK.md`, `docs/prd/VIRALINMAS_MASTER_CHECKLIST.md`, PRD/architecture/security/operations yang relevan.
4. Source dan automated tests pada `main` terbaru.
5. Bukti runtime terbaru yang diberikan OWNER; snapshot lama hanya referensi.

GitHub adalah authority teknis. Notion diparkir dari workflow engineering; jangan mengklaim sinkronisasi yang tidak dilakukan. Konflik material dihentikan sebagai **OWNER DECISION REQUIRED**.

- OWNER menentukan tujuan produk, prioritas, biaya, dan izin runtime. Agent menangani engineering secara mandiri dalam scope tersebut.
- Beri penilaian teknis sendiri. Jangan menyetujui usulan hanya untuk menyenangkan OWNER. Pisahkan fakta, asumsi, preferensi, dan keputusan produk; jelaskan pilihan yang lemah/berisiko beserta alternatif dan rekomendasi.
- Gunakan Bahasa Indonesia yang ringkas dan mudah dipahami. Kondisi perangkat OWNER selalu **UNKNOWN** sampai dinyatakan pada percakapan yang sedang berjalan; jangan mengulang pertanyaan perangkat jika tidak menghambat pekerjaan.
- Jangan meminta persetujuan ulang untuk detail implementasi yang sudah tercakup dalam tujuan. Diskusikan lagi hanya bila fakta baru mengubah arah produk, biaya, kontrak lintas repo, keamanan/data, atau risiko production secara material.

## Peran WEB legacy dan keputusan OWNER (2026-10-16)

- Repo ini adalah WEB lama yang masih berjalan dan menjadi referensi kontrak/fitur bagi `faiqulhikam07/viralinmas-web-next`; **implementasi refactor WEB dikerjakan di WEB NEXT**. Jangan mengubah fitur/runtime WEB legacy tanpa scope dan izin terpisah. Task dokumentasi lintas repo yang diberikan OWNER boleh memperbarui dokumen di branch review khusus.
- Sumber resmi tujuh repo adalah akun `faiqulhikam07`. `viralinmas7` hanya runner cadangan; kesamaan nama tidak berarti repo atau state yang sama. Codex memang berfokus WEB NEXT; GPT Chat dapat mengerjakan GitHub untuk tugas lain.
- OWNER menentukan tujuan dan izin production, agent mengelola source, test, dokumentasi teknis yang terdampak, dan pembaruan dependency sendiri. OWNER handbook berbahasa Indonesia dan ramah junior.
- Perintah Windows PowerShell/VPS Bash harus satu blok siap tempel; berikan jalur PASS/error yang telah terprediksi dalam pesan yang sama, jangan meminta hasil berkali-kali tanpa kebutuhan keputusan. Prompt executor berupa teks siap copas.
- Saat OWNER meminta **branch review**, jangan merge ke main tanpa izin meskipun default AGENT-AUTO.
- VPS folder/data/service sudah dipisahkan, jangan membangun ulang. Staging hanya data tester/dummy dan tidak mem-backup database staging; backup production manual dulu via SFTP, 9Router adalah **satu aplikasi**.
- Status VPS snapshot 2026-10-16 ada pada `faiqulhikam07/viralinmas-ops/docs/OPERATIONS.md` dan bukan pemeriksaan real-time. Database fisik PAYMENT/MEDIA dapat shared untuk kontrak tertentu, tetapi ownership data tetap per aplikasi.

## Scope, task, dan memory

- Kerjakan hanya repo ini kecuali OWNER memberi scope lintas repo secara eksplisit. Jangan membaca/mengubah sibling repo sekadar untuk mencari konteks.
- Task ledger: `docs/CURRENT_TASK.md`. Product map: `docs/prd/VIRALINMAS_MASTER_CHECKLIST.md`. Task ID: `VIR-WEB-### / domain ID existing`.
- Tujuan yang sudah disetujui mengizinkan agent membagi langkah, commit, dan test sendiri. Jangan menciptakan fitur, product scope, atau Task ID baru tanpa authority OWNER/orchestrator.
- Status source: `BELUM / PROSES / BLOCKED / PARKIR / DONE`. Status runtime dilaporkan terpisah: `NOT RUN / STAGING PASS / PRODUCTION PASS`. Source dapat DONE bila acceptance source resmi lengkap; jangan menyamarkannya sebagai runtime/deployment PASS.
- Simpan hanya keputusan teknis stabil di dokumen canonical. Jangan jadikan SHA, hasil runner sesaat, status host, riwayat chat, atau credential sebagai memory permanen. Jangan membuat `SOUL.md`, `USER.md`, atau `MEMORY.md` duplikat.

## Eksekusi mandiri dan Git

Default adalah **AGENT-AUTO**:

```text
latest main → branch/worktree aman → inspect → implement → test → docs terdampak
→ commit → reconcile main → merge/push main → verify remote main
```

- OWNER dapat mengubah ke OWNER-MANUAL secara eksplisit. PR hanya jika OWNER meminta atau GitHub mewajibkan.
- Cek remote, HEAD, branch, dan worktree sebelum edit. Jangan menimpa WIP, force-push, reset/rewrite unrelated history, atau memakai `git add .`; stage exact paths.
- Main merge hanya untuk kandidat exact SHA yang lolos required source gates. Merge ke main bukan izin staging atau production.
- Agent boleh memperbaiki kegagalan dalam scope sampai stabil. Jangan berhenti untuk pilihan teknis kecil yang dapat diputuskan dari source/tests.

## Validation berbasis risiko

- Docs/comment-only: diff check, format/link/reference yang terdampak.
- Perubahan kecil terisolasi: focused tests + compile/lint/typecheck yang tersedia + regresi area terkait.
- Feature, DB, security, concurrency, integration, atau refactor besar: focused/negative tests, migration/compatibility checks, lalu full regression yang relevan.
- Runtime/production: source gates lebih dulu, kemudian staging; production hanya dengan izin OWNER terpisah dan rollback yang jelas.
- Jangan melemahkan test agar hijau. Catat setiap gate sebagai `PASS / FAIL / NOT RUN / UNVERIFIED`; GitHub Actions yang gagal sebelum test dimulai adalah `NOT RUN`.
- Runner utama adalah executor saat ini. Runner cadangan hanya alat verifikasi terhadap repo asal + exact SHA, memakai fixture disposable dan tanpa credential/data production.
- Bila GitHub Actions akun utama tidak dapat berjalan, OWNER mengizinkan private runner repo `viralinmas7/viralinmas-ops` bila aksesnya benar-benar tersedia. Repo itu bukan source authority; kegagalan sebelum test dimulai tetap `NOT RUN`.

## Runtime, data, dan secret

- Agent tidak SSH atau menjalankan command VPS. Bila runtime dibutuhkan, OWNER menjalankan command terarah; ikuti peta runbook/deployment dari `docs/START_HERE.md`.
- Default runtime target adalah STAGING terisolasi. Production mutation/deploy/restart/migration/live provider memerlukan izin OWNER eksplisit.
- Jangan menampilkan atau commit token, password, API key, session, private key, DSN lengkap, `.env`, dump, backup payload, atau data user privat.
- Jangan meminjam production/sibling resources sebagai fallback. Cegah dua poller/worker/scheduler menulis state yang sama tanpa koordinasi yang terbukti.

## Invariant repo

- Pertahankan authorization/re-auth, idempotency, checkout/payment, entitlement, privacy, dan kontrak backend/frontend.
- Backend, frontend, Alembic, dan kontrak PAYMENT/shared PostgreSQL harus diperiksa sebagai satu impact map bila perubahan menyentuh batas tersebut.
- Authority desain WEB adalah `docs/design/DESIGN.md`; jangan memaksa pola UI bot Telegram ke WEB.

## Skills lokal

- `.agents/skills/viralinmas-safe-change/SKILL.md`: gunakan untuk feature, bug, refactor, migration, integration, atau release review yang berisiko.
- `.agents/skills/viralinmas-ui-quality/SKILL.md`: gunakan hanya saat task menyentuh tombol, caption, navigasi, halaman, atau visual.
- Skill membantu metode kerja; skill tidak boleh mengalahkan instruksi OWNER, file ini, atau kontrak repo. Jangan memuat semua skill pada setiap task.

## Laporan

Mulai dengan bahasa sederhana: **Pekerjaan, Hasil, Artinya, Yang berubah, Pengujian, Risiko, Langkah berikutnya**. Setelah itu sertakan branch/SHA, command, jumlah PASS/FAIL/SKIP/NOT RUN, dan blocker teknis. Jangan mengarang PASS, DONE, deploy, atau akses yang tidak terjadi.
