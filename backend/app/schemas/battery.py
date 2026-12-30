import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import BatteryLifecycleStatus, CustodyStatus, HolderType


class BatteryCreateRequest(BaseModel):
    serial_number: str = Field(min_length=1, max_length=128)
    qr_code: str = Field(min_length=1, max_length=255)
    battery_type: str = Field(min_length=1, max_length=64)
    organization_id: uuid.UUID | None = None


class BatteryLifecycleUpdateRequest(BaseModel):
    lifecycle_status: BatteryLifecycleStatus


class CustodyRecordOut(BaseModel):
    id: uuid.UUID
    battery_id: uuid.UUID
    holder_type: HolderType
    holder_user_id: uuid.UUID | None
    holder_station_id: uuid.UUID | None
    accountable_org_id: uuid.UUID
    fleet_id: uuid.UUID | None
    vehicle_id: uuid.UUID | None
    status: CustodyStatus
    started_at: datetime
    ended_at: datetime | None


class CustodyEventOut(BaseModel):
    id: uuid.UUID
    battery_id: uuid.UUID
    from_custody_id: uuid.UUID | None
    to_custody_id: uuid.UUID
    actor_user_id: uuid.UUID
    event_type: str
    created_at: datetime


class BatteryOut(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    serial_number: str
    qr_code: str
    battery_type: str
    lifecycle_status: BatteryLifecycleStatus
    current_custody_id: uuid.UUID | None
    version: int
    current_custody: CustodyRecordOut | None = None


class CustodyTransitionRequest(BaseModel):
    holder_type: HolderType
    holder_user_id: uuid.UUID | None = None
    holder_station_id: uuid.UUID | None = None
    accountable_org_id: uuid.UUID | None = None
    fleet_id: uuid.UUID | None = None
    vehicle_id: uuid.UUID | None = None
    expected_version: int | None = None
    event_type: str = Field(default="DIRECT_TRANSFER", min_length=1, max_length=64)
