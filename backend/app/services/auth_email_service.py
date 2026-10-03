import os
import smtplib
from email.message import EmailMessage


class AuthEmailDeliveryError(RuntimeError):
    pass


def _enabled(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().casefold() in {"1", "true", "yes", "on"}


def auth_email_delivery_enabled() -> bool:
    return _enabled("AUTH_EMAIL_DELIVERY_ENABLED", False)


def auth_public_base_url() -> str:
    return os.getenv("AUTH_PUBLIC_BASE_URL", "http://localhost:3000").rstrip("/")


def send_auth_email(*, recipient: str, subject: str, text_body: str) -> None:
    """Provider-neutral SMTP boundary for security emails.

    Disabled by default. Credentials are read only from environment variables;
    callers/tests can replace this function without any live provider action.
    """
    if not auth_email_delivery_enabled():
        raise AuthEmailDeliveryError("Auth email delivery belum dikonfigurasi.")

    host = os.getenv("AUTH_SMTP_HOST", "").strip()
    sender = os.getenv("AUTH_EMAIL_FROM", "").strip()
    username = os.getenv("AUTH_SMTP_USERNAME", "").strip()
    password = os.getenv("AUTH_SMTP_PASSWORD", "")
    port_raw = os.getenv("AUTH_SMTP_PORT", "587").strip()

    if not host or not sender:
        raise AuthEmailDeliveryError("Konfigurasi auth SMTP belum lengkap.")

    try:
        port = int(port_raw)
    except ValueError as exc:
        raise AuthEmailDeliveryError("AUTH_SMTP_PORT tidak valid.") from exc

    message = EmailMessage()
    message["From"] = sender
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(text_body)

    try:
        with smtplib.SMTP(host, port, timeout=10) as smtp:
            if _enabled("AUTH_SMTP_STARTTLS", True):
                smtp.starttls()
            if username:
                if not password:
                    raise AuthEmailDeliveryError(
                        "AUTH_SMTP_PASSWORD wajib saat AUTH_SMTP_USERNAME diisi."
                    )
                smtp.login(username, password)
            smtp.send_message(message)
    except AuthEmailDeliveryError:
        raise
    except Exception as exc:
        raise AuthEmailDeliveryError("Pengiriman email auth gagal.") from exc
