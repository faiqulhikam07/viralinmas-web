"""Dedicated Customer Login Bot V1 Runner.

Runs long-polling on Telegram getUpdates separately from FastAPI Web,
handles private /start <challenge>, extracts authoritative Telegram user ID,
and sends signed proofs to Web internal proof API.

Usage:
    python scripts/run_customer_login_bot.py            # poll loop
    python scripts/run_customer_login_bot.py --once     # single poll iteration
    python scripts/run_customer_login_bot.py --dry-run  # validate config + status preview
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
    parser = argparse.ArgumentParser(description="Run the Dedicated Customer Login Bot V1.")
    parser.add_argument("--once", action="store_true", help="Run a single poll iteration then exit.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate config and print a startup preview without any Telegram calls.",
    )
    parser.add_argument(
        "--max-iterations",
        type=int,
        default=0,
        help="Stop after N iterations (0 = unlimited).",
    )
    return parser.parse_args(argv)


def _resolve_update_offset(update: dict) -> int | None:
    update_id = update.get("update_id")
    if isinstance(update_id, int):
        return update_id + 1
    return None


def poll_once(config, transport, offset: int | None = None) -> int | None:
    from app.services.customer_telegram_login_bot_service import (
        CustomerLoginBotError,
        parse_login_update,
        send_proof_to_web,
    )

    try:
        updates = transport.get_updates(
            offset=offset,
            timeout=int(config.customer_telegram_login_bot_poll_timeout_seconds),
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

        parsed = parse_login_update(update)
        if parsed is None:
            continue

        update_id = parsed["update_id"]
        chat_id = parsed["chat_id"]
        telegram_user_id = parsed["telegram_user_id"]
        telegram_username = parsed["telegram_username"]
        challenge = parsed["challenge"]

        token_secret = config.customer_telegram_proof_secret
        secret_val = (
            token_secret.get_secret_value()
            if hasattr(token_secret, "get_secret_value")
            else (token_secret or "")
        )

        try:
            res = send_proof_to_web(
                web_url=config.customer_telegram_login_bot_web_url,
                key_id=config.customer_telegram_proof_key_id,
                secret=secret_val,
                bot_key=config.customer_telegram_auth_bot_key,
                challenge=challenge,
                telegram_user_id=telegram_user_id,
                telegram_username=telegram_username,
                event_id=str(update_id),
            )
            print(f"proof accepted for user {telegram_user_id}, status: {res.get('status')}")
            # Optional simple confirmation message after proof received;
            # failure of sendMessage must NOT cancel or fail the proof already received.
            if chat_id is not None:
                try:
                    transport.send_message(
                        chat_id=chat_id,
                        text="Login berhasil! Silakan kembali ke browser Anda.",
                    )
                except Exception as ex:  # noqa: BLE001
                    print(f"warning: confirmation send_message failed: {ex.__class__.__name__}")
        except CustomerLoginBotError as exc:
            print(f"login bot proof error: {exc}")
        except Exception as exc:  # noqa: BLE001
            print(f"update processing error: {exc.__class__.__name__}")

    return offset


def build_runtime(dry_run: bool = False):
    from app.core.config import settings
    from app.services.customer_telegram_login_bot_service import validate_login_bot_config
    from app.services.telegram_api_client import TelegramApiClient

    validate_login_bot_config(settings)

    if dry_run:
        print("Customer Login Bot dry-run: configuration is valid (fail-closed check passed).")
        return settings, None

    token_secret = settings.customer_telegram_login_bot_token
    token_val = (
        token_secret.get_secret_value()
        if hasattr(token_secret, "get_secret_value")
        else (token_secret or "")
    )
    client = TelegramApiClient(token=token_val)
    return settings, client


def main(argv=None):
    args = parse_args(argv)
    try:
        config, transport = build_runtime(dry_run=args.dry_run)
    except Exception as exc:
        print(f"FATAL: Customer login bot failed configuration validation: {exc}")
        sys.exit(1)

    if args.dry_run:
        return 0

    print("Starting Customer Login Bot V1 poll loop...")
    offset: int | None = None
    iterations = 0

    try:
        while True:
            iterations += 1
            offset = poll_once(config, transport, offset=offset)
            if args.once or (args.max_iterations > 0 and iterations >= args.max_iterations):
                break
            time.sleep(float(config.customer_telegram_login_bot_poll_interval_seconds))
    except KeyboardInterrupt:
        print("Customer Login Bot stopped by user.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
