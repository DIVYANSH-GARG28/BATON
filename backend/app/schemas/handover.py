import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import HandoverStatus, HolderType, RiskLevel, SignalResult, SignalType


class HandoverCreateRequest(BaseModel):
    battery_id: uuid.UUID
    proposed_holder_type: HolderType
    proposed_holder_user_id: uuid.UUID | None = None
    proposed_holder_station_id: uuid.UUID | None = None
    proposed_accountable_org_id: uuid.UUID | None = None
    proposed_fleet_id: uuid.UUID | None = None
    proposed_vehicle_id: uuid.UUID | None = None
    idempotency_key: str = Field(min_length=1, max_length=128)
    expires_in_minutes: int = Field(default=60, ge=1, le=1440)


class HandoverAckRequest(BaseModel):
    notes: str | None = None


class VerificationSignalRequest(BaseModel):
    signal_type: SignalType
    result: SignalResult
    source: str = Field(default="MOBILE_APP", max_length=64)
    evidence_id: uuid.UUID | None = None
    details: dict | None = None


class ConditionReportRequest(BaseModel):
    condition_grade: str = Field(min_length=1, max_length=32)
    damage_noted: bool = False
    notes: str | None = None


class HandoverOut(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    battery_id: uuid.UUID
    initiator_user_id: uuid.UUID
    from_custody_id: uuid.UUID
    proposed_holder_type: HolderType
    proposed_holder_user_id: uuid.UUID | None
    proposed_holder_station_id: uuid.UUID | None
    proposed_accountable_org_id: uuid.UUID
    proposed_fleet_id: uuid.UUID | None
    proposed_vehicle_id: uuid.UUID | None
    status: HandoverStatus
    risk_score: int
    risk_level: RiskLevel
    idempotency_key: str
    expires_at: datetime
