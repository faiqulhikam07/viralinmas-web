from datetime import datetime

from pydantic import BaseModel, Field


class AdminData(BaseModel):
    id: int
    username: str
    role: str
    is_active: bool
    created_at: datetime


class AdminCreate(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=12, max_length=255)
    owner_password: str = Field(min_length=1, max_length=255)


class AdminUpdate(BaseModel):
    is_active: bool
    owner_password: str = Field(min_length=1, max_length=255)
