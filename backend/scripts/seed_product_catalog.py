from app.db.session import SessionLocal
from app.services.product_catalog_service import seed_payment_bot_catalog


def main() -> None:
    with SessionLocal() as db:
        seed_payment_bot_catalog(db)
    print("Payment Bot product catalog seeded.")


if __name__ == "__main__":
    main()
