# VIRALINMAS Workspace Normalization Report

Tanggal audit: 11 September 2026
Workspace: `C:\dev-vir`

## Ringkasan

Canonical Payment telah dinormalisasi menjadi `C:\dev-vir\payment-bot` tanpa
clone ulang. Dua repository lama, backup Git induk, database rehearsal, dan
artefak patch longgar dipindahkan ke archive. Tidak ada repository legacy atau
file owner unik yang dihapus.

## Audit top-level sebelum normalisasi

| Item | Evidence ringkas | Klasifikasi | Hasil |
|---|---|---|---|
| `.git-parent-backup` | 560 file, 1.350.280 byte, berisi object/ref Git unik | ARCHIVE | `_archive/2026-09-11-normalization/git-parent-backup` |
| `.vscode` | 1 file, 40 byte | KEEP ACTIVE | Tetap di root |
| `_backup` | 2 file, 4.362 byte, recovery code yang ditolak | KEEP | Tetap di root; jangan hapus tanpa owner review |
| `_rehearsal` | 2 database, 847.872 byte | ARCHIVE | `_archive/2026-09-11-normalization/rehearsal` |
| `payment-next` | Git bersih, branch `feat/postgres-storage-cutover`, HEAD `b2f2fc3` | RENAME / KEEP ACTIVE | Menjadi `payment-bot` |
| `payment-bot` lama | Git `main`, HEAD `c8f2ce1`, ahead 1 | ARCHIVE | `payment-bot-legacy-c8f2ce1` |
| `refactor-bot` | Git `main`, HEAD `2b46136`, README modified | ARCHIVE | `refactor-bot-legacy-2b46136` |
| `viralinmas-web` | Git aktif, branch `wip/b03f-2a-postgres-verification`, HEAD `ae6e7f4` saat audit awal | KEEP ACTIVE | Tetap di root |
| `apply_patch.py` | Installer patch B03 lama; SHA-256 `2B7F3C7F8FE09592EAC30B5711817FDF31E0AAF914D91619FE9F936232BFD6A3` | ARCHIVE | `workspace-loose-artifacts/` |
| `BATCH-01-MANIFEST.md` | Manifest historis; SHA-256 `A3A02EE4DB27AAB7AC5661E5C0A40D6FF5FF7D96EE33574A9F4C556B8E8662B1` | ARCHIVE | `workspace-loose-artifacts/` |
| `BATCH-02-MANIFEST.md` | Manifest historis; SHA-256 `DC7BD3ECCB47B05EF6EC2D34745F9567EF7CAA2E5904E6A710ED1CA15BAF0632` | ARCHIVE | `workspace-loose-artifacts/` |
| `PAYMENT_BOT_REVIEW.txt` | Review lama unik; SHA-256 `D5D8B6C4607C272238B9CECFE16B83924AF9315F232048977C640DA4404228FE` | ARCHIVE | `workspace-loose-artifacts/` |
| `payment_transaction_worker_service.py` | Patch source unik/obsolete; tidak identik dengan web aktif | ARCHIVE | `workspace-loose-artifacts/` |
| `README.txt` | Instruksi patch B03 lama; SHA-256 `0A5D2CBCC66D634FFE6A2D142F2EB5D60E130095E33F908EC306E9A55045AB99` | ARCHIVE | `workspace-loose-artifacts/` |
| `test_payment_transaction_recovery_regression.py` | Exact duplicate file tracked di web; SHA-256 `40903CD10D38556C5724E86D61BF2E3C383A8C525604AD4632766EDE94E49042` | SAFE DELETE, tetapi archive-first | `workspace-loose-artifacts/` |
| `VIRALINMAS_SETUP_PC_BARU_DAN_PROMPT_AWAL.md` | Panduan owner unik dan masih berguna | KEEP ACTIVE / UPDATE | Tetap di root, diperbarui ke layout baru |
| `VIRALINMAS.code-workspace` | Workspace aktif | KEEP ACTIVE / UPDATE | Hanya memuat Web dan canonical Payment |
| `WORKSPACE_AUDIT.txt` | Snapshot audit sebelum normalisasi | ARCHIVE | `workspace-loose-artifacts/` |

`payment_transaction_worker_service.py` longgar memiliki SHA-256
`4D06234BE8412A0AC06C047F889102AD5EFEAA68E365276D3D0E9A84087FB757`;
file aktif web memiliki SHA-256
`C14C2EC5AF36776A0DB834ED798CAD2C49B54F3C10878F24B28127CAA29F0E01`.
Karena tidak identik, file longgar tidak dihapus.

## Integritas repository yang dipindahkan

- Canonical: HEAD `b2f2fc3c6d5cca8d6f32930a5ae3a8fc16de6eaf`, history memuat
  `9e0047ef977a1e908da96a6cd6a94c1abdfc1a43`.
- Legacy Payment: HEAD `c8f2ce1c0a4168f29703c8e4dbeaf5325b66adc7`, `.git` utuh,
  tetap ahead 1 dari `origin/main`.
- Legacy reference: HEAD `2b46136dc7579ecd164ca4eb9ffe91bd6e7acdbb`, `.git` utuh,
  perubahan owner `README.md` tetap ada.

## Deleted

Tidak ada file data atau repository yang dihapus. Yang dihapus hanya dua
direktori `.git` kosong (0 file/0 byte) dan dua parent kosong yang tercipta dari
percobaan `Move-Item` parsial. Repository legacy lengkap sudah diverifikasi ada
di archive sebelum cleanup tersebut.

## Payment validation setelah rename

- Branch: `feat/postgres-storage-cutover`.
- HEAD: `b2f2fc3c6d5cca8d6f32930a5ae3a8fc16de6eaf`.
- Origin: `https://github.com/faiqulhikam07/bot-payment.git`.
- History `9e0047e`: ditemukan.
- Full unittest: 79/79 PASS.
- `python -m compileall -q .`: PASS.
- `git diff --check`: PASS.
- Canonical sempat diverifikasi bersih tepat setelah rename; setelah referensi
  path aktif diperbarui, working tree memiliki satu perubahan terencana pada
  `verify_entitlement_migration.py`.

## Owner review

- Isi `_backup/recovery-rejected-2026-09-10` unik; pertahankan sampai owner
  menentukan retention.
- Archive rehearsal berisi database lokal; jangan commit atau bagikan.
- Rename/transfer remote GitHub dan rename path VPS belum dilakukan.
- `media-bot` tidak ditemukan dan tidak dibuat.

## Safety

Audit tidak membuka atau mencetak `.env`, token, password, database URL, atau
isi database. Tidak ada SSH, deploy, production mutation, commit, atau push.
