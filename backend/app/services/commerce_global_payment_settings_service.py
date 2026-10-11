"""OWNER-controlled, global manual method availability for WEB Commerce only."""
from urllib.parse import urlsplit

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import AdminUser, AuditLog, CommerceManualMethodSettings

METHODS = ("QRIS", "DANA")


class GlobalPaymentSettingsConflict(Exception):
    pass


def _configured(method: str) -> bool:
    # Legacy offer allowlist stays an independent live-payment safety gate.
    if not any(item.strip() for item in settings.commerce_manual_allowed_offers.split(",")):
        return False
    if method == "QRIS":
        instructions = settings.commerce_manual_qris_instructions.strip()
        url = settings.commerce_manual_qris_image_url.strip()
        if not instructions or not url:
            return False
        parsed = urlsplit(url)
        return (
            parsed.scheme == "https" and bool(parsed.hostname)
            and not parsed.username and not parsed.password and not parsed.fragment
        )
    if method == "DANA":
        return bool(settings.commerce_manual_dana_instructions.strip())
    return False


def method_enabled(db: Session, method: str, *, lock: bool = False) -> bool:
    if method not in METHODS or not _configured(method):
        return False
    statement = select(CommerceManualMethodSettings).where(CommerceManualMethodSettings.id == 1)
    if lock:
        # PostgreSQL share lock serializes new checkout against OWNER switch-off.
        statement = statement.with_for_update(read=True)
    row = db.scalar(statement)
    return bool(row and getattr(row, f"{method.lower()}_enabled"))


def settings_data(db: Session) -> dict:
    row = db.get(CommerceManualMethodSettings, 1)
    qris_enabled = bool(row and row.qris_enabled)
    dana_enabled = bool(row and row.dana_enabled)
    qris_ready = _configured("QRIS")
    dana_ready = _configured("DANA")
    return {
        "qris_enabled": qris_enabled,
        "dana_enabled": dana_enabled,
        "qris_ready": qris_ready,
        "dana_ready": dana_ready,
        "qris_available": qris_enabled and qris_ready,
        "dana_available": dana_enabled and dana_ready,
        "gateway_available": False,  # PG remains PARKIR, never switched on here.
    }


def update_settings(db: Session, *, owner: AdminUser, qris_enabled: bool,
                    dana_enabled: bool, reason: str) -> dict:
    try:
        row = db.scalar(select(CommerceManualMethodSettings).where(
            CommerceManualMethodSettings.id == 1
        ).with_for_update())
        if row is None:
            # Missing migration / singleton cannot be treated as an enabled state.
            raise GlobalPaymentSettingsConflict("Pengaturan Commerce belum siap.")
        if qris_enabled and not _configured("QRIS"):
            raise GlobalPaymentSettingsConflict("Instruksi QRIS atau allowlist belum valid.")
        if dana_enabled and not _configured("DANA"):
            raise GlobalPaymentSettingsConflict("Instruksi DANA atau allowlist belum valid.")
        before = {"QRIS": row.qris_enabled, "DANA": row.dana_enabled}
        after = {"QRIS": qris_enabled, "DANA": dana_enabled}
        if before != after:
            row.qris_enabled = qris_enabled
            row.dana_enabled = dana_enabled
            db.add(AuditLog(
                admin_user_id=owner.id,
                action="commerce.payment_methods.update",
                resource_type="commerce_manual_method_settings",
                resource_id="1",
                description="OWNER mengubah metode pembayaran global WEB.",
                details={"before": before, "after": after, "reason": reason.strip()},
            ))
        db.commit()
        return settings_data(db)
    except Exception:
        db.rollback()
        raise
