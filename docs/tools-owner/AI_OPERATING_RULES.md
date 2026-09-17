# VIRALINMAS AI Operating Rules

**Status:** Canonical — satu-satunya workflow AI aktif
**Updated:** 2026-09-17
**Applies to:** seluruh repository dan pekerjaan VIRALINMAS

Owner tidak memakai tier/nama agent tetap (mis. tier Daily/Heavy/Max sudah tidak
dipakai). Owner menentukan sendiri Agent/model yang dipakai per batch. Policy di
dokumen ini tidak bergantung pada provider, model, atau nama agent tertentu.

## 1. Alur kerja

```text
OWNER (final authority)
→ diskusi dengan GPT Chat (Technical Lead)
→ GPT Chat menentukan batch pekerjaan + acceptance criteria
→ GPT Chat memberikan prompt siap copas
→ OWNER menentukan sendiri Agent/model yang dipakai
→ Agent implement + test sebanyak mungkin
→ Agent memberikan report
→ GPT Chat review → PASS / FIX
→ jika PASS: GPT Chat memberi command Git dalam satu blok
→ OWNER menjalankan Git
→ lanjut batch berikutnya
```

- **Owner** = final authority untuk product decision, Git mutation, deploy,
  production, secret, dan destructive action.
- **GPT Chat** = Technical Lead: planning, scope, acceptance criteria, review
  diff/test/report, troubleshooting, keputusan PASS/FIX, dan command Git.
- **Agent** = executor lokal: implement + automated testing semaksimal mungkin,
  lalu report. Agent tidak menentukan agent/model berikutnya.
- Repository, source, tests, Git history, dan canonical docs adalah continuity
  layer. Percakapan AI bukan source of truth permanen.

## 2. Hard safety rules

1. AI tidak melakukan Git mutation tanpa instruksi owner untuk exact action.
2. Jangan gunakan `git add .`; owner stage path-spesifik.
3. Jangan menampilkan atau menyimpan secret, private identifier, production
   data, recovery material, atau provider credential.
4. Jangan menyentuh VPS, production DB, live Telegram/payment, migration, atau
   deploy tanpa exact authorization.
5. Satu writer per file/domain.
6. Jangan menimpa WIP lokal atau menggunakan destructive Git/filesystem action.
7. Jangan claim test, push, merge, staging, deploy, atau production tanpa
   evidence dari environment yang sesuai.
8. Stop dan eskalasi bila contract, architecture, data safety, atau authority
   ambigu.

## 3. Testing policy

Owner bukan tester manual utama. Jika test masih bisa dilakukan Agent, gunakan:

- automated test (unit/integration), mock, fake client, dummy data, fixture,
  seeder;
- disposable PostgreSQL / isolated test environment;
- frontend lint/build, browser automation jika tersedia.

Jangan meminta owner test manual jika masih bisa dibuktikan Agent. Jika
benar-benar tidak dapat diuji otomatis, report wajib menulis:

```text
BUTUH TEST OWNER: YA
ALASAN: ...
```

Jika tidak: `BUTUH TEST OWNER: TIDAK`.

**Telegram testing policy:** Telegram live bukan gate rutin setiap batch.
Payment Bot, Media Bot, dan Menfess sudah memiliki source bot masing-masing;
prioritas sekarang adalah Web/control-plane dan migrasi. Gunakan
mock/fake/offline/staging sebanyak mungkin. Telegram live/E2E hanya dilakukan
mendekati Web siap atau untuk membuktikan contract kritis. Production tetap
tidak boleh disentuh tanpa izin owner.

## 4. Batch

- Default batch adalah satu coherent feature slice: coding → audit → test →
  docs → owner Git checkpoint.
- Jangan sengaja membiarkan batch nanggung (setengah jadi tanpa alasan teknis).
- Jangan broaden scope, membuka secret, atau menyentuh production tanpa exact
  authorization.
- Critical/high-risk checkpoint menuju production memerlukan senior final
  review (reviewer siapa pun; safety policy tidak bergantung satu model).

## 5. Cross-repo work

Default buka satu repo. Root `C:\dev-vir` hanya untuk task lintas repo yang
dinyatakan eksplisit dengan batas READ, WRITE, dan DO NOT EDIT. Shared
database/payment changes harus memeriksa contract Web dan Payment.

## 6. Telegram identity policy

- Bot platform owner, application owner/admin, dan channel/group owner berbeda.
- Application role menggunakan IDs dari environment/config.
- Repo tidak menyimpan private handle, numeric user/chat ID, token, invite
  link, atau account recovery data.
- Jangan membuat replacement bot atau revoke token hanya karena account
  operator sementara tidak dapat diakses.

## 7. Evidence and reporting

Bedakan level: CODED → AUTOMATED TESTED → LOCAL PASS → STAGING PASS →
PRODUCTION VERIFIED. Jangan melompati level tanpa evidence.

Format report default Agent:

```text
DONE
- ...

PROSES
- ...

BELUM
- ...

FILES CHANGED
- ...

VALIDATION
- ...

BUTUH TEST OWNER
- TIDAK

STOP — NO GIT MUTATION
```

## 8. Documentation ownership

- Active task: `docs/CURRENT_TASK.md` (satu-satunya).
- Portfolio status: Master Checklist.
- Product contract: Master PRD.
- Stable/merged milestone: root CHANGELOG.
- Decisions: `docs/project/DECISIONS.md`.
- Owner tutorial/command: `docs/tools-owner/START_HERE.md`.

## 9. Change policy

Hard safety rules berubah hanya melalui keputusan owner yang eksplisit.
Provider, model, dan tool availability boleh berubah tanpa mengubah authority
atau production safety.
