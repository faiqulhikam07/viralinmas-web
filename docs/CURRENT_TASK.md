# Current Task

## ACTIVE TASK

Konsolidasi dokumentasi VIRALINMAS Web dan Payment Bot.

## STATUS

`LOCAL VALIDATION IN PROGRESS`

Perubahan dokumentasi dan perbaikan lint frontend berada pada working tree
lokal. Belum ada commit dan belum ada push.

## LAST COMPLETED

- Expiry-aware active state pada web.
- Package duration dan persistent expiry reminder contract.
- Bot reminder H-3/H-1 dengan stale-claim recovery dan safe retry.
- Production deployment hardening untuk web + bot.
- Audit dokumentasi terhadap source, config, migration, tests, dan scripts.

## IN PROGRESS

- Warning lint React pada detail Telegram Action telah diperbaiki.
- Backend test, frontend lint, dan frontend production build telah dijalankan
  lokal. Validasi PostgreSQL bersama bot masih memerlukan Docker atau staging
  non-production.

## BLOCKER

Tidak ada blocker dokumentasi.

Production runtime status tidak dapat diverifikasi dari repository dan dicatat
sebagai `UNKNOWN`.

## KNOWN TECHNICAL FOLLOW-UP

Sebagian helper entitlement legacy pada bot hanya memfilter
`status='active'`, tanpa memfilter `expires_at`. Web sudah expiry-aware.
Verifikasi/fix lintas-repo diperlukan pada task development terpisah setelah
owner mengizinkan development dilanjutkan.

## NEXT STEP

1. Sediakan PostgreSQL development/staging non-production untuk test integrasi
   bersama Payment Bot.
2. Owner review perubahan dokumentasi dan perbaikan lint.
3. Commit/push hanya bila owner meminta.
4. Setelah itu, tentukan task development berikutnya secara eksplisit.
