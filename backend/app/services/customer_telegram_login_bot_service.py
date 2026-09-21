import hashlib
import time
from typing import Any

import httpx

from app.core.config import settings
from app.services.customer_telegram_proof_service import expected_signature


class CustomerLoginBotError(Exception):
    pass


def validate_login_bot_config(cfg: Any = settings) -> None:
    token = cfg.customer_telegram_login_bot_token
    token_val = (
        token.get_secret_value()
        if hasattr(token, "get_secret_value")
        else (token or "")
    )
    if not token_val or token_val.strip().casefold() in {"", "change_me", "changeme", "token"}:
        raise CustomerLoginBotError("Login bot token is not configured or unsafe.")

    bot_key = cfg.customer_telegram_auth_bot_key
    if not bot_key or bot_key.strip().casefold() in {"", "change_me", "changeme"}:
        raise CustomerLoginBotError("Customer telegram auth bot key is not configured.")

    key_id = cfg.customer_telegram_proof_key_id
    if not key_id or key_id.strip().casefold() in {"", "change_me", "changeme"}:
        raise CustomerLoginBotError("Proof key ID is not configured.")

    secret = cfg.customer_telegram_proof_secret
    secret_val = (
        secret.get_secret_value()
        if hasattr(secret, "get_secret_value")
        else (secret or "")
    )
    if not secret_val or secret_val.strip().casefold() in {"", "change_me", "changeme", "secret"}:
        raise CustomerLoginBotError("Proof secret is not configured or unsafe.")


def parse_login_update(update: dict[str, Any]) -> dict[str, Any] | None:
    update_id = update.get("update_id")
    if not isinstance(update_id, int):
        return None

    message = update.get("message")
    if not isinstance(message, dict):
        return None

    chat = message.get("chat")
    if not isinstance(chat, dict) or chat.get("type") != "private":
        return None

    from_user = message.get("from")
    if not isinstance(from_user, dict):
        return None

    user_id = from_user.get("id")
    if not isinstance(user_id, int) or user_id <= 0:
        return None

    username = from_user.get("username")
    if username is not None and not isinstance(username, str):
        username = None

    text = message.get("text")
    if not isinstance(text, str) or not text.startswith("/start "):
        return None

    challenge = text.removeprefix("/start ").strip()
    if not challenge or len(challenge) < 20 or len(challenge) > 255:
        return None

    return {
        "update_id": update_id,
        "chat_id": chat.get("id"),
        "telegram_user_id": user_id,
        "telegram_username": username,
        "challenge": challenge,
    }


def send_proof_to_web(
    *,
    web_url: str,
    key_id: str,
    secret: str,
    bot_key: str,
    challenge: str,
    telegram_user_id: int,
    telegram_username: str | None,
    event_id: str,
    timeout: float = 10.0,
    max_attempts: int = 3,
) -> dict[str, Any]:
    payload = {
        "challenge": challenge,
        "telegram_user_id": telegram_user_id,
        "telegram_username": telegram_username,
        "bot_key": bot_key,
    }
    import json
    raw_body = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    path = "/api/v1/internal/customer-auth/telegram/proofs"
    endpoint = f"{web_url.rstrip('/')}{path}"

    attempt = 0
    last_exc: Exception | None = None

    while attempt < max_attempts:
        attempt += 1
        issued_at = str(int(time.time()))
        signature = expected_signature(
            method="POST",
            path=path,
            key_id=key_id,
            issued_at=issued_at,
            event_id=event_id,
            raw_body=raw_body,
        )
        headers = {
            "X-Viralinmas-Key-Id": key_id,
            "X-Viralinmas-Timestamp": issued_at,
            "X-Viralinmas-Event-Id": event_id,
            "X-Viralinmas-Signature": signature,
            "Content-Type": "application/json",
        }
        try:
            with httpx.Client(timeout=timeout) as client:
                response = client.post(endpoint, content=raw_body, headers=headers)
            if response.status_code == 200:
                try:
                    return response.json()
                except Exception:
                    return {"status": "VERIFIED"}
            # Do not retry on client/terminal errors (400, 401, 403, 404, 409, 410)
            if 400 <= response.status_code < 500:
                raise CustomerLoginBotError(
                    f"Proof rejected by Web (status {response.status_code}): {response.text}"
                )
            # Retry on 5xx or server errors
            if response.status_code >= 500:
                last_exc = CustomerLoginBotError(
                    f"Web server error (status {response.status_code}): {response.text}"
                )
                if attempt < max_attempts:
                    time.sleep(0.1 * (2 ** (attempt - 1)))
                    continue
                raise last_exc
        except httpx.HTTPError as exc:
            last_exc = exc
            if attempt < max_attempts:
                time.sleep(0.1 * (2 ** (attempt - 1)))
                continue
            raise CustomerLoginBotError("Network error sending proof to Web.") from last_exc

    if last_exc:
        raise CustomerLoginBotError("Failed to send proof after max attempts.") from last_exc
    raise CustomerLoginBotError("Failed to send proof.")
