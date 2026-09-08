import sys
from pathlib import Path

backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from sqlalchemy import select
from app.auth.password import hash_password
from app.db.session import SessionLocal
from app.models import AdminRole, AdminUser

def seed_dev_owner(username: str = "masvir", password: str = "masvir") -> None:
    with SessionLocal() as db:
        existing = db.scalar(
            select(AdminUser).where(AdminUser.username == username)
        )

        if existing:
            existing.password_hash = hash_password(password)
            existing.role = AdminRole.OWNER
            existing.is_active = True
            db.commit()
            print(f"Owner '{username}' berhasil diperbarui! Password: '{password}'")
        else:
            owner = AdminUser(
                username=username,
                password_hash=hash_password(password),
                role=AdminRole.OWNER,
                is_active=True,
            )
            db.add(owner)
            db.commit()
            db.refresh(owner)
            print(f"Owner '{username}' berhasil dibuat! ID: {owner.id}, Password: '{password}'")

if __name__ == "__main__":
    seed_dev_owner()