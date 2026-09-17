"""Phase 2C one-shot operations collector (OPS-007..OPS-010).

Runs one iteration of every collector against the configured database:
queue check, system check, TLS check (configured domains only), release
check — updating HealthComponents and triggering/resolving deduped alerts.

Safe by default: no Telegram, no queue mutation, no shell, no daemon.
Scheduling is the deployment's responsibility (cron/systemd timer).

Usage:
    python scripts/run_operations_checks.py            # one iteration
    python scripts/run_operations_checks.py --dry-run  # metrics only, no DB writes
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> int:
    parser = argparse.ArgumentParser(description="Run one operations check iteration.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Collect metrics without DB writes (no health upserts, no alerts).",
    )
    args = parser.parse_args()

    from app.core.config import settings
    from app.db.session import SessionLocal
    from app.services import operational_monitoring_service as oms

    failures: list[str] = []
    session = SessionLocal()
    try:
        # OPS-007 — queues
        try:
            if args.dry_run:
                metrics = oms.collect_queue_metrics(session)
            else:
                metrics = oms.run_queue_health_check(session)
            for m in metrics:
                print(f"QUEUE   : {m.queue_key} [{m.classification}] {m.to_metadata()}")
        except Exception as exc:  # noqa: BLE001
            failures.append(f"queue: {exc.__class__.__name__}: {exc}")

        # OPS-008 — system resources
        try:
            if args.dry_run:
                system = oms.collect_system_metrics()
            else:
                system = oms.run_system_health_check(
                    session,
                    disk_warning=settings.ops_disk_warning_percent,
                    disk_critical=settings.ops_disk_critical_percent,
                    memory_warning=settings.ops_memory_warning_percent,
                    memory_critical=settings.ops_memory_critical_percent,
                )
            print(f"SYSTEM  : disk={system.get('disk', {}).get('percent')}% "
                  f"memory={system.get('memory', {}).get('percent', 'n/a')}% "
                  f"uptime={system.get('process', {}).get('uptime_seconds')}s")
        except Exception as exc:  # noqa: BLE001
            failures.append(f"system: {exc.__class__.__name__}: {exc}")

        # OPS-009 — TLS (configured domains only)
        domains = [d.strip() for d in settings.ops_tls_domains.split(",") if d.strip()]
        if domains:
            try:
                results = oms.run_tls_health_check(
                    session if not args.dry_run else _NullSession(),
                    domains,
                    warning_days=settings.ops_tls_warning_days,
                    critical_days=settings.ops_tls_critical_days,
                    timeout_seconds=settings.ops_tls_timeout_seconds,
                    probe=(lambda h, **kw: _offline_skip(h)) if args.dry_run else oms.probe_certificate,
                )
                for r in results:
                    print(f"TLS     : {r.hostname} [{r.status}] days={r.days_remaining}")
            except Exception as exc:  # noqa: BLE001
                failures.append(f"tls: {exc.__class__.__name__}: {exc}")
        else:
            print("TLS     : no domains configured (ops_tls_domains empty)")

        # OPS-010 — release drift
        try:
            if args.dry_run:
                health = oms.collect_release_health(session)
            else:
                health = oms.run_release_health_check(session)
            print(f"RELEASE : [{health.status}] drift={health.drift or 'none'} "
                  f"db={health.db_revision} head={health.expected_head}")
        except Exception as exc:  # noqa: BLE001
            failures.append(f"release: {exc.__class__.__name__}: {exc}")
    finally:
        session.close()

    if failures:
        print("\nCHECK FAILURES:")
        for f in failures:
            print(f"  - {f}")
        return 1
    print("\nAll operations checks completed.")
    return 0


def _offline_skip(hostname: str):
    """Dry-run placeholder: no network, report unknown."""
    from app.services.operational_monitoring_service import TLSStatus

    return TLSStatus(hostname, None, None, "unknown", error="DryRunNoNetwork")


class _NullSession:
    """Dry-run session stand-in: collectors that only read still work."""

    def execute(self, *a, **k):  # pragma: no cover
        raise RuntimeError("dry-run must not execute DB statements")

    def scalar(self, *a, **k):  # pragma: no cover
        raise RuntimeError("dry-run must not execute DB statements")


if __name__ == "__main__":
    raise SystemExit(main())
