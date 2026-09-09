import os
import sys
from pathlib import Path

backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from sqlalchemy import select

from app.auth.password import hash_password
from app.core.config import settings
from app.db.session import SessionLocal
from app.models import AdminRole, AdminUser


def seed_dev_owner() -> None:
    if settings.app_env == "production":
        raise RuntimeError(
            "seed_dev_owner tidak boleh dijalankan pada APP_ENV=production."
        )

    username = os.getenv(
        "DEV_OWNER_USERNAME",
        "dev-owner",
    ).strip()
    password = os.getenv(
        "DEV_OWNER_PASSWORD",
        "change-me-dev-owner",
    )

    if not username:
        raise ValueError("DEV_OWNER_USERNAME tidak boleh kosong.")

    if len(password) < 12:
        raise ValueError("DEV_OWNER_PASSWORD minimal 12 karakter.")

    with SessionLocal() as db:
        existing = db.scalar(
            select(AdminUser).where(AdminUser.username == username)
        )

        if existing:
            existing.password_hash = hash_password(password)
            existing.role = AdminRole.OWNER
            existing.is_active = True
            db.commit()
            print(f"DEV OWNER '{username}' berhasil diperbarui.")
            return

        owner = AdminUser(
            username=username,
            password_hash=hash_password(password),
            role=AdminRole.OWNER,
            is_active=True,
        )
        db.add(owner)
        db.commit()
        db.refresh(owner)
        print(f"DEV OWNER '{username}' berhasil dibuat. ID: {owner.id}")


if __name__ == "__main__":
    seed_dev_owner()
