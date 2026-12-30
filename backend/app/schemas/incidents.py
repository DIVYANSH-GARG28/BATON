import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import (
    IncidentSeverity,
    IncidentStatus,
    IncidentType,
    ReconciliationStatus,
)


class IncidentCreateRequest(BaseModel):
    battery_id: uuid.UUID
    incident_type: IncidentType
    severity: IncidentSeverity
    detected_source: str = Field(default="HUMAN_REPORT", max_length=64)


class IncidentActionRequest(BaseModel):
    action_type: str = Field(min_length=1, max_length=64)
    notes: str | None = None


class IncidentResolveRequest(BaseModel):
    resolution: str = Field(min_length=1)


class InvestigationStepRequest(BaseModel):
    step_type: str = Field(min_length=1, max_length=64)
    summary: str = Field(min_length=1)
    status: str = Field(default="COMPLETED", max_length=32)


class IncidentOut(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    battery_id: uuid.UUID
    incident_type: IncidentType
    severity: IncidentSeverity
    status: IncidentStatus
    detected_source: str
    resolution: str | None
    created_at: datetime
    resolved_at: datetime | None


class EvidenceOut(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    uploaded_by: uuid.UUID
    storage_key: str
    file_name: str
    content_type: str
    size_bytes: int
    checksum_sha256: str
    created_at: datetime


class ReconciliationCreateRequest(BaseModel):
    station_id: uuid.UUID
    battery_id: uuid.UUID
    observed_condition: str = Field(min_length=1, max_length=64)
    notes: str | None = None


class ReconciliationOut(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    station_id: uuid.UUID
    battery_id: uuid.UUID
    conducted_by: uuid.UUID
    status: ReconciliationStatus
    observed_condition: str | None
    notes: str | None
    incident_id: uuid.UUID | None = None
    gap_id: uuid.UUID | None = None
