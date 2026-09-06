from getpass import getpass

from sqlalchemy import select

from app.auth.password import hash_password
from app.db.session import SessionLocal
from app.models import AdminRole, AdminUser


def main() -> None:
    username = input("Admin username: ").strip()

    if not username:
        print("Username tidak boleh kosong.")
        return

    password = getpass("Admin password: ")
    confirm_password = getpass("Ulangi password: ")

    if password != confirm_password:
        print("Password tidak sama.")
        return

    if len(password) < 12:
        print("Password minimal 12 karakter.")
        return

    with SessionLocal() as db:
        existing = db.scalar(
            select(AdminUser).where(AdminUser.username == username)
        )

        if existing:
            print("Username sudah digunakan.")
            return

        admin = AdminUser(
            username=username,
            password_hash=hash_password(password),
            role=AdminRole.ADMIN,
            is_active=True,
        )

        db.add(admin)
        db.commit()
        db.refresh(admin)

        print(f"ADMIN berhasil dibuat. ID: {admin.id}")


if __name__ == "__main__":
    main()