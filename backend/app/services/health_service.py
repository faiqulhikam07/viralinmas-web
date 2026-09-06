from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.db.session import engine
from app.schemas.health import DatabaseHealth, HealthData


def get_health() -> HealthData:
    database = DatabaseHealth(status="ok")

    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        # Do not leak DSN/password or raw DB errors to the frontend.
        database = DatabaseHealth(
            status="error",
            message=exc.__class__.__name__,
        )

    return HealthData(
        app=settings.app_name,
        environment=settings.app_env,
        status="ok" if database.status == "ok" else "degraded",
        database=database,
    )
