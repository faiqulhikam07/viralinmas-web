"""Monitor Bot V1 runner (MON-001).

Internal OWNER/ADMIN Telegram bot. READ-ONLY + ACKNOWLEDGE only.
Does NOT start with the backend — run explicitly:

    python scripts/run_monitor_bot.py            # poll loop
    python scripts/run_monitor_bot.py --once     # single poll iteration
    python scripts/run_monitor_bot.py --dry-run  # validate config + status preview, no Telegram calls

Fail fast on invalid config. One malformed update never crashes the loop.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path
from typing import Any

if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Run the Monitor Bot V1 poll loop.")
    parser.add_argument("--once", action="store_true", help="Run a single poll iteration then exit.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate config and print a /status preview without any Telegram calls.",
    )
    parser.add_argument(
        "--max-iterations",
        type=int,
        default=0,
        help="Stop after N iterations (0 = unlimited, for tests).",
    )
    return parser.parse_args(argv)


def _resolve_update_offset(update: dict) -> int | None:
    update_id = update.get("update_id")
    if isinstance(update_id, int):
        return update_id + 1
    return None


def poll_once(db, config, transport, offset: int | None = None) -> int | None:
    """One poll iteration. Never raises on malformed updates; returns next offset."""
    from app.services import monitor_bot_service as svc

    try:
        updates = transport.get_updates(
            offset=offset,
            timeout=int(config.poll_timeout_seconds),
        )
    except Exception as exc:  # noqa: BLE001
        print(f"poll error: {exc.__class__.__name__}")
        return offset
    if not isinstance(updates, list):
        print("poll error: InvalidUpdates")
        return offset
    for update in updates:
        if not isinstance(update, dict):
            continue
        new_offset = _resolve_update_offset(update)
        if new_offset is not None:
            offset = new_offset
        try:
            chat_id, reply = svc.handle_update(db, config, update)
        except Exception as exc:  # noqa: BLE001
            print(f"update error: {exc.__class__.__name__}")
            continue
        if chat_id is None or reply is None:
            continue
        try:
            transport.send_message(chat_id=chat_id, text=reply)
        except Exception as exc:  # noqa: BLE001
            print(f"reply error: {exc.__class__.__name__}")
    try:
        stats = svc.scan_and_notify(db, config, transport)
        if stats.get("sent"):
            print(f"notified: {stats['sent']} alert(s)")
    except Exception as exc:  # noqa: BLE001
        print(f"notify error: {exc.__class__.__name__}")
    return offset


def build_runtime(dry_run: bool = False):
    """Validate config (+token unless dry-run). Returns (config, transport|None)."""
    from app.core.config import settings
    from app.services.monitor_bot_config import build_monitor_config
    from app.services.monitor_bot_transport import (
        TelegramMonitorTransport,
        get_monitor_telegram_client,
    )

    try:
        config = build_monitor_config(settings)
    except ValueError as exc:
        print(f"STOP: invalid Monitor Bot config ({exc}).")
        return None, None
    if dry_run:
        return config, None
    try:
        transport = TelegramMonitorTransport(
            client=get_monitor_telegram_client(settings)
        )
    except (ValueError, Exception) as exc:  # noqa: BLE001
        print(f"STOP: invalid Monitor Bot token config ({exc.__class__.__name__}).")
        return None, None
    return config, transport


def run_forever(*, once: bool = False, dry_run: bool = False, max_iterations: int = 0) -> int:
    from app.db.session import SessionLocal
    from app.services import monitor_bot_service as svc

    config, transport = build_runtime(dry_run=dry_run)
    if config is None:
        return 2

    if dry_run:
        db = SessionLocal()
        try:
            print("CONFIG: OK "
                  f"(operators={len(config.operators)}, "
                  f"notify={'on' if config.notify_enabled else 'off'})")
            print()
            operator_id = config.operators[0].telegram_user_id
            print(svc.handle_update(
                db, config,
                {"message": {"from": {"id": operator_id},
                             "chat": {"id": operator_id},
                             "text": "/status"}},
            )[1])
        finally:
            db.close()
        return 0

    assert transport is not None
    print(f"Monitor Bot V1 started (operators={len(config.operators)}, "
          f"notify={'on' if config.notify_enabled else 'off'}). Ctrl+C to stop.")

    offset: int | None = None
    iterations = 0
    try:
        while True:
            iterations += 1
            db = SessionLocal()
            try:
                offset = poll_once(db, config, transport, offset)
            finally:
                db.close()
            if once:
                break
            if max_iterations > 0 and iterations >= max_iterations:
                break
            time.sleep(config.poll_interval_seconds)
    except KeyboardInterrupt:
        print("Monitor Bot stopped.")
    return 0


def main(argv: Any = None) -> int:
    args = parse_args(argv)
    return run_forever(once=args.once, dry_run=args.dry_run, max_iterations=args.max_iterations)


if __name__ == "__main__":
    raise SystemExit(main())
