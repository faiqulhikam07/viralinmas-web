Oke, lanjutkan pekerjaan berdasarkan `docs/CURRENT_TASK.md`.

Sebelum coding:

1. jelaskan task yang akan dikerjakan
2. jelaskan root cause jika ini bug
3. sebutkan file yang akan diubah
4. jelaskan pendekatan
5. jelaskan cara testing

Kemudian implementasikan.

Rules:

* jangan rewrite project
* jangan mengubah file yang tidak berkaitan
* jangan menghapus fitur existing
* jangan mengganti dependency tanpa alasan
* jangan mengubah architecture besar tanpa persetujuan
* jangan menyentuh production secret
* jangan commit `.env`

Setelah selesai:

1. jalankan test
2. cek `git diff`
3. cek `git status`
4. cek kemungkinan secret ikut berubah
5. update `CURRENT_TASK.md`
6. update `AI_HANDOFF.md`
7. update `CHANGELOG_AI.md`

Kemudian berikan laporan:

TASK:
CHANGED FILES:
IMPLEMENTED:
TESTED:
TEST RESULT:
KNOWN ISSUES:
NEXT STEP:
GIT STATUS:
