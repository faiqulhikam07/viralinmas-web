from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


# Health Schemas
class HealthComponentData(BaseModel):
    id: int
    component_key: str
    component_type: str
    name: str
    status: Literal["healthy", "degraded", "unhealthy", "unknown"]
    message: str | None = None
    last_checked_at: datetime | None = None
    last_seen_at: datetime | None = None
    status_changed_at: datetime | None = None
    consecutive_failures: int = 0
    metadata_json: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime


class HealthComponentRecordRequest(BaseModel):
    component_key: str = Field(min_length=1, max_length=100)
    component_type: str = Field(min_length=1, max_length=50)
    name: str | None = Field(default=None, max_length=100)
    status: Literal["healthy", "degraded", "unhealthy", "unknown"]
    message: str | None = Field(default=None, max_length=255)
    metadata_json: dict[str, Any] | None = None


class HealthSummaryData(BaseModel):
    overall_status: Literal["healthy", "degraded", "unhealthy", "unknown"]
    total_components: int
    healthy_count: int
    degraded_count: int
    unhealthy_count: int
    unknown_count: int
    active_alerts_count: int
    open_incidents_count: int
    components: list[HealthComponentData]


# Alert Schemas
class AlertData(BaseModel):
    id: int
    source: str
    fingerprint: str
    severity: Literal["INFO", "WARNING", "CRITICAL"]
    status: Literal["active", "acknowledged", "resolved"]
    title: str
    message: str | None = None
    occurrence_count: int
    opened_at: datetime
    last_seen_at: datetime
    acknowledged_at: datetime | None = None
    acknowledged_by_id: int | None = None
    resolved_at: datetime | None = None
    resolved_by_id: int | None = None
    resolution_note: str | None = None
    metadata_json: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime


class AlertCreateRequest(BaseModel):
    source: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=1, max_length=200)
    fingerprint: str | None = Field(default=None, max_length=128)
    severity: Literal["INFO", "WARNING", "CRITICAL", "info", "warning", "critical"] = "WARNING"
    message: str | None = None
    metadata_json: dict[str, Any] | None = None

    @field_validator("severity", mode="before")
    @classmethod
    def normalize_severity(cls, v: str) -> str:
        if isinstance(v, str):
            v_upper = v.strip().upper()
            if v_upper in {"INFO", "WARNING", "CRITICAL"}:
                return v_upper
        return v


class AlertAcknowledgeRequest(BaseModel):
    note: str | None = Field(default=None, max_length=1000)


class AlertResolveRequest(BaseModel):
    resolution_note: str = Field(min_length=1, max_length=1000)


# Incident Schemas
class IncidentData(BaseModel):
    id: int
    incident_number: str
    title: str
    description: str | None = None
    severity: Literal["INFO", "WARNING", "CRITICAL"]
    status: Literal["open", "acknowledged", "resolved"]
    source: str
    alert_id: int | None = None
    opened_at: datetime
    acknowledged_at: datetime | None = None
    acknowledged_by_id: int | None = None
    resolved_at: datetime | None = None
    resolved_by_id: int | None = None
    resolution_note: str | None = None
    metadata_json: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime


class IncidentCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    source: str = Field(min_length=1, max_length=100)
    severity: Literal["INFO", "WARNING", "CRITICAL", "info", "warning", "critical"] = "WARNING"
    description: str | None = None
    alert_id: int | None = None
    metadata_json: dict[str, Any] | None = None

    @field_validator("severity", mode="before")
    @classmethod
    def normalize_severity(cls, v: str) -> str:
        if isinstance(v, str):
            v_upper = v.strip().upper()
            if v_upper in {"INFO", "WARNING", "CRITICAL"}:
                return v_upper
        return v


class IncidentAcknowledgeRequest(BaseModel):
    note: str | None = Field(default=None, max_length=1000)


class IncidentResolveRequest(BaseModel):
    resolution_note: str = Field(min_length=1, max_length=1000)
