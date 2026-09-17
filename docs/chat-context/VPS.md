# VPS Chat Context

Updated: 2026-09-17

## PURPOSE

Infrastructure/operations continuity. Bukan tempat menyimpan credential.

## WORK LOCATION

VPS/infrastructure target (bukan repository aplikasi tunggal).

## SOURCE OF TRUTH

1. Keputusan owner terbaru + verifikasi langsung sebelum operasi.
2. Runbook/deployment docs repo yang relevan.
3. Status service/version dinamis selalu diverifikasi ulang; file ini bukan source live.

## DONE

- UNVERIFIED sampai diverifikasi pada chat VPS.

## PROSES

- UNVERIFIED sampai diverifikasi pada chat VPS.

## BELUM

- UNVERIFIED sampai diverifikasi pada chat VPS.

## LAST CHECKPOINT

- UNVERIFIED sampai diverifikasi pada chat VPS.

## NEXT

- Saat chat VPS digunakan: verifikasi service/status/version target sebelum tindakan apa pun.

## IMPORTANT BOUNDARIES

- VPS dapat menjalankan service penting; jangan stop/restart/edit service tanpa alasan dan izin owner.
- Jangan menyimpan IP/private credential/token/password di file context.
- Kategori service yang boleh disebut: application runtime, PostgreSQL, reverse proxy/web, 9Router, personal AI tooling.
- Current service/version/status dianggap dinamis dan diverifikasi sebelum operasi.
- Production action perlu explicit owner approval.
- Backup/recovery/owner-private data tidak boleh dibaca otomatis.
