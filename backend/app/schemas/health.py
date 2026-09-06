from typing import Literal

from pydantic import BaseModel


class DatabaseHealth(BaseModel):
    status: Literal["ok", "error"]
    message: str | None = None


class HealthData(BaseModel):
    app: str
    environment: str
    status: Literal["ok", "degraded"]
    database: DatabaseHealth
