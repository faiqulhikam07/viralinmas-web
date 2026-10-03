from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator


_KEY_PATTERN = r"^[a-z0-9]+(?:[_-][a-z0-9]+)*$"
_VERSION_PATTERN = r"^[A-Za-z0-9]+(?:[._+-][A-Za-z0-9]+)*$"
_ALLOWED_RUNTIME_METADATA_KEYS = {"runtime", "entrypoint", "python_version"}
_FORBIDDEN_RUNTIME_KEY_PARTS = (
    "token",
    "secret",
    "password",
    "credential",
    "artifact",
    "image",
    "path",
    "url",
    "host",
    "server",
    "vps",
)


def _strip(value: Any) -> Any:
    return value.strip() if isinstance(value, str) else value


def _validate_runtime_metadata(value: dict[str, str]) -> dict[str, str]:
    unknown = set(value) - _ALLOWED_RUNTIME_METADATA_KEYS
    if unknown:
        raise ValueError(
            "runtime_metadata hanya menerima key non-secret: "
            + ", ".join(sorted(_ALLOWED_RUNTIME_METADATA_KEYS))
        )
    for key, item in value.items():
        lowered = key.lower()
        if any(part in lowered for part in _FORBIDDEN_RUNTIME_KEY_PARTS):
            raise ValueError("runtime_metadata tidak boleh berisi lokasi atau secret.")
        stripped = item.strip()
        if not stripped:
            raise ValueError(f"runtime_metadata.{key} tidak boleh kosong.")
        value[key] = stripped
    return value


class BotDefinitionCreate(BaseModel):
    key: str = Field(min_length=1, max_length=100, pattern=_KEY_PATTERN)
    product_id: int = Field(gt=0)

    @field_validator("key")
    @classmethod
    def _strip_key(cls, value: str) -> str:
        return value.strip()


class BotDefinitionUpdate(BaseModel):
    is_active: bool


class BotReleaseCreate(BaseModel):
    version: str = Field(min_length=1, max_length=64, pattern=_VERSION_PATTERN)
    runtime_metadata: dict[str, str] = Field(default_factory=dict)
    is_current: bool = False

    @field_validator("version")
    @classmethod
    def _strip_version(cls, value: str) -> str:
        return value.strip()

    @field_validator("runtime_metadata")
    @classmethod
    def _metadata_is_non_secret(cls, value: dict[str, str]) -> dict[str, str]:
        return _validate_runtime_metadata(value)


class BotReleaseUpdate(BaseModel):
    runtime_metadata: dict[str, str] | None = None
    is_current: bool | None = None
    is_active: bool | None = None

    @field_validator("runtime_metadata")
    @classmethod
    def _metadata_is_non_secret(
        cls, value: dict[str, str] | None
    ) -> dict[str, str] | None:
        if value is None:
            return None
        return _validate_runtime_metadata(value)


class BotDefinitionCreateRequest(BotDefinitionCreate):
    """Covered mutation input: fresh OWNER password is mandatory."""

    owner_password: str


class BotDefinitionUpdateRequest(BotDefinitionUpdate):
    """Covered mutation input: fresh OWNER password is mandatory."""

    owner_password: str


class BotReleaseCreateRequest(BotReleaseCreate):
    """Covered mutation input: fresh OWNER password is mandatory."""

    owner_password: str


class BotReleaseUpdateRequest(BotReleaseUpdate):
    """Covered mutation input: fresh OWNER password is mandatory."""

    owner_password: str

class BotReleaseData(BaseModel):
    id: int
    definition_id: int
    version: str
    runtime_metadata: dict[str, str]
    is_current: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime


class BotDefinitionData(BaseModel):
    id: int
    key: str
    product_id: int
    product_slug: str
    product_name: str
    is_active: bool
    current_release: BotReleaseData | None
    created_at: datetime
    updated_at: datetime
