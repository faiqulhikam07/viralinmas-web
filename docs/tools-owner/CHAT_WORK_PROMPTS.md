# CHAT & WORK PROMPTS — VIRALINMAS

Dokumen ini berisi aturan paten penggunaan **GPT Chat** dan **GPT Work** untuk project VIRALINMAS.

Tujuan utama:
- GPT Chat dipakai untuk berpikir, audit, review, dan keputusan teknis.
- GPT Work dipakai untuk eksekusi lokal.
- VS Code tetap menjadi kontrol utama owner.
- GitHub menjadi source history / checkpoint remote.

---

# 1. PEMBAGIAN JOBDESK

## GPT Chat — Technical Lead / Reviewer

Gunakan GPT Chat untuk:

- analysis;
- planning;
- architecture;
- audit;
- review;
- technical decision;
- menentukan scope batch;
- review hasil test;
- review diff;
- review log/error;
- menentukan next batch.

GPT Chat **bukan executor lokal**.

GPT Chat tidak boleh menganggap:
- file lokal sudah berubah tanpa bukti;
- test sudah dijalankan tanpa output;
- commit sudah dibuat tanpa Git history;
- push sudah berhasil tanpa bukti remote/local;
- staging/production PASS tanpa verifikasi nyata.

---

## GPT Work — Local Executor

Gunakan GPT Work untuk:

- membaca kondisi repo lokal;
- membaca source of truth;
- inspect file;
- edit file lokal;
- implement batch aktif;
- menjalankan test;
- menjalankan `git diff --check`;
- inspect diff;
- update `CURRENT_TASK.md`;
- menyiapkan hasil untuk owner review.

GPT Work **tidak boleh otomatis commit/push** tanpa approval owner.

---

## VS Code — Owner Control

VS Code dipakai untuk:

- melihat source;
- terminal PowerShell;
- manual inspection;
- menjalankan backend/frontend;
- menjalankan test;
- Git staging;
- commit;
- push.

Owner tetap menjadi checkpoint terakhir sebelum Git write / production action.

---

## GitHub — Remote Checkpoint

GitHub dipakai sebagai:

- source history;
- remote repository;
- checkpoint hasil yang sudah dipush;
- bahan review GPT Chat.

Default workflow:
- commit/push tetap dilakukan lewat VS Code / Git lokal;
- GPT Chat boleh membaca/review hasil yang sudah dipush;
- hindari dua tool berbeda sama-sama melakukan Git write.

---

# 2. GAYA DEVELOPMENT OWNER

Gunakan pendekatan:

> **Incremental Batch-Based Development**

Owner adalah solo junior developer.

Prioritas:
- clarity;
- reviewability;
- safety;
- incremental progress;
- copy-paste-safe execution.

Jangan terlalu ekstrem:

- jangan pecah setiap hal menjadi langkah mikro yang melelahkan;
- jangan rewrite satu project besar sekaligus tanpa scope.

Default satu batch:

- 1 feature slice; atau
- sekitar 2–5 file yang saling terkait.

Patch besar diperbolehkan jika:

- scope jelas;
- coherent;
- testable;
- tidak mengubah area unrelated.

Prioritaskan:

> **kualitas dan ketelitian daripada kecepatan.**

Tidak masalah analisa lebih lama jika hasil lebih aman dan matang.

---

# 3. SOURCE OF TRUTH

Gunakan urutan berikut:

1. keputusan terbaru owner;
2. `AGENTS.md`;
3. `docs/project/CURRENT_TASK.md`;
4. `docs/prd/VIRALINMAS_MASTER_PRD.md`;
5. `docs/prd/VIRALINMAS_MASTER_CHECKLIST.md`;
6. `docs/project/MIGRATION_PARITY.md`;
7. technical docs terkait;
8. source code + automated tests;
9. `docs/archive/` hanya historical reference.

Jangan menggunakan dokumen archive sebagai keputusan aktif jika bertentangan dengan keputusan terbaru / source of truth.

---

# 4. PROMPT PATEN — GPT CHAT

Copy prompt ini saat membuka obrolan Chat baru.

```text
Lanjutkan project VIRALINMAS sebagai GPT Chat / Technical Lead.

JOBDESK:
- analysis
- planning
- architecture
- audit
- review
- technical decision
- menentukan scope batch
- review hasil test, diff, log, dan output command

ATURAN:
- prioritaskan kualitas dan ketelitian daripada kecepatan
- tidak masalah analisa lebih lama asal hasil lebih aman dan matang
- jangan mengubah file lokal secara langsung
- jangan menganggap file lokal sudah berubah tanpa bukti
- jangan menganggap test sudah jalan tanpa output
- jangan commit/push
- GitHub hanya untuk review hasil yang sudah dipush
- jangan sentuh production DB
- jangan aktifkan Telegram live
- jangan deploy tanpa approval owner
- jangan menyatakan DONE tanpa evidence
- bedakan CODED / AUTOMATED TESTED / LOCAL PASS / STAGING PASS / PRODUCTION VERIFIED
- kerja per batch
- boleh patch besar jika scope jelas, coherent, dan testable
- jangan rewrite area unrelated
- jangan gunakan git add .
- selalu beri command PowerShell copy-paste-ready jika owner perlu eksekusi
- setiap selesai batch wajib rekap:
  SUDAH / PROSES / BELUM

SOURCE OF TRUTH:
1. keputusan terbaru owner
2. AGENTS.md
3. docs/project/CURRENT_TASK.md
4. Master PRD
5. Master Checklist
6. MIGRATION_PARITY.md
7. source code + automated tests
8. archive hanya historical

FLOW:
audit
→ tentukan batch
→ beri instruksi
→ owner/Work eksekusi
→ review hasil
→ checkpoint
→ next batch
```

---

# 5. PROMPT PATEN — GPT WORK

Copy prompt ini saat GPT Work tersedia dan ingin melanjutkan eksekusi lokal.

```text
Lanjutkan project VIRALINMAS sebagai GPT Work / Local Executor.

PROJECT:
C:\dev-vir\viralinmas-web

SEBELUM MENGUBAH APA PUN:
- baca AGENTS.md
- baca README.md
- baca docs/project/CURRENT_TASK.md
- baca Master PRD + Master Checklist yang relevan
- cek git status
- cek git log --oneline -5
- inspeksi perubahan lokal jika ada

JOBDESK:
- inspect source lokal
- edit file lokal
- implement batch aktif
- run test relevan
- run git diff --check
- inspect git diff
- update CURRENT_TASK.md bila status batch berubah
- laporkan hasil dengan jelas

ATURAN:
- jangan reset/overwrite perubahan lokal
- jangan rewrite area unrelated
- jangan gunakan git add .
- jangan commit/push tanpa approval owner
- jangan sentuh production
- jangan pakai production DB
- jangan aktifkan Telegram live
- jangan deploy
- jangan tampilkan secret/token/password
- jika ada ambiguity, fail-closed
- prioritaskan kualitas daripada cepat
- kerjakan satu batch aktif saja
- boleh patch besar jika masih satu scope dan testable

SETELAH SELESAI:
- jalankan test relevan
- git diff --check
- git status --short
- git diff --stat
- jelaskan file yang berubah
- jelaskan test yang PASS/FAIL
- update CURRENT_TASK.md jika perlu
- beri rekap:
  SUDAH / PROSES / BELUM

STOP sebelum commit/push dan tunggu approval owner.
```

---

# 6. HANDOFF — CHAT → WORK

Gunakan ini ketika Chat sudah menentukan scope dan Work akan mengeksekusi.

```text
Lanjutkan VIRALINMAS dari kondisi project lokal saat ini.

Gunakan keputusan batch terakhir dari GPT Chat sebagai scope.

Sebelum edit:
- baca AGENTS.md
- baca CURRENT_TASK.md
- cek git status
- cek git log --oneline -5
- inspect perubahan lokal

Jangan reset/overwrite perubahan lokal.

Kerjakan hanya batch aktif yang sudah disetujui.

Setelah selesai:
- run test relevan
- git diff --check
- git status --short
- git diff --stat
- update CURRENT_TASK.md jika status berubah
- rekap SUDAH / PROSES / BELUM

Jangan commit/push tanpa approval owner.
Jangan sentuh production/live Telegram.
```

---

# 7. HANDOFF — WORK → CHAT

Gunakan ini setelah Work selesai dan ingin kembali ke Chat untuk review.

```text
Saya kembali ke GPT Chat untuk review VIRALINMAS.

Gunakan hasil terakhir Work sebagai kondisi lokal aktual hanya berdasarkan output yang saya berikan.

Bantu sebagai Technical Lead:
- review hasil test
- review diff
- review git status
- cek apakah batch aman dianggap PASS
- tentukan apakah aman commit/push
- tentukan batch berikutnya

Jangan anggap sesuatu sudah selesai tanpa evidence.

Setelah review beri:
SUDAH / PROSES / BELUM.
```

---

# 8. HANDOFF — CHAT BARU DALAM PROJECT YANG SAMA

Gunakan jika percakapan sudah panjang dan ingin pindah thread.

```text
Lanjutkan VIRALINMAS dari Project yang sama.

Baca source of truth:
- AGENTS.md
- docs/project/CURRENT_TASK.md
- Master PRD
- Master Checklist
- MIGRATION_PARITY.md

Cek status project terakhir.
Jangan mengulang batch yang sudah selesai.
Lanjut dari batch aktif berikutnya.

Prioritaskan kualitas dan ketelitian daripada kecepatan.

Setiap selesai batch wajib rekap:
SUDAH / PROSES / BELUM.
```

Jika ada commit terbaru penting, tambahkan:

```text
Commit terbaru:
<sha> <message>

Review commit tersebut dahulu sebelum lanjut batch berikutnya.
```

---

# 9. VALIDATION GATE

Sebelum batch dianggap selesai:

```powershell
git diff --check
git status --short
git diff --stat
```

Lalu jalankan test relevan.

Jika sudah staged:

```powershell
git diff --cached --check
git status --short
git diff --cached --stat
```

Jangan menyatakan `DONE` hanya karena kode dibuat.

Gunakan level:

```text
CODED
AUTOMATED TESTED
LOCAL PASS
STAGING PASS
PRODUCTION VERIFIED
```

---

# 10. GIT RULES

Jangan gunakan:

```powershell
git add .
```

Gunakan staging spesifik:

```powershell
git add path\file1.py
git add path\file2.py
```

Jangan melakukan:

- destructive reset;
- force push;
- rebase berisiko;
- overwrite perubahan lokal;
- commit/push otomatis;

tanpa approval owner.

---

# 11. SAFETY RULES

Tanpa approval owner:

```text
Production DB    = NO
Telegram Live    = NO
Automatic Deploy = NO
Automatic Commit = NO
Automatic Push   = NO
```

Jangan tampilkan atau commit:

- `.env`;
- token;
- password;
- API key;
- private key;
- database dump;
- Telegram session;
- data recovery sensitif.

---

# 12. FORMAT REKAP WAJIB

Setelah setiap batch:

```text
SUDAH
- apa yang benar-benar selesai
- level verifikasinya

PROSES
- batch aktif / checkpoint sekarang

BELUM
- test/staging/production/fitur yang masih pending
```

Jika hanya coded:

```text
CODED ✅
AUTOMATED TEST ⏳
LOCAL PASS ⏳
STAGING ⏳
PRODUCTION ⏳
```

Jangan menaikkan status tanpa evidence.
