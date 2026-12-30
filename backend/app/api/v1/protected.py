import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import OrgContext, require_permission
from app.models.custody import Battery

router = APIRouter(prefix="/api/v1", tags=["tenant-ops"])


class BatteryCreateRequest(BaseModel):
    serial_number: str
    qr_code: str
    battery_type: str
    organization_id: uuid.UUID | None = None  # Ignored for authority; must not override OrgContext


class BatteryOut(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    serial_number: str
    qr_code: str
    battery_type: str


@router.get("/batteries", response_model=list[BatteryOut])
def list_batteries(
    org_ctx: OrgContext = Depends(require_permission("battery:read")),
    db: Session = Depends(get_db),
) -> list[BatteryOut]:
    rows = db.scalars(
        select(Battery).where(Battery.organization_id == org_ctx.organization_id)
    ).all()
    return [
        BatteryOut(
            id=b.id,
            organization_id=b.organization_id,
            serial_number=b.serial_number,
            qr_code=b.qr_code,
            battery_type=b.battery_type,
        )
        for b in rows
    ]


@router.post("/batteries", response_model=BatteryOut, status_code=status.HTTP_201_CREATED)
def create_battery(
    payload: BatteryCreateRequest,
    org_ctx: OrgContext = Depends(require_permission("battery:write")),
    db: Session = Depends(get_db),
) -> BatteryOut:
    # Never trust client-supplied organization_id
    if payload.organization_id is not None and payload.organization_id != org_ctx.organization_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot create battery for another organisation",
        )
    bat = Battery(
        organization_id=org_ctx.organization_id,
        serial_number=payload.serial_number,
        qr_code=payload.qr_code,
        battery_type=payload.battery_type,
    )
    db.add(bat)
    db.commit()
    db.refresh(bat)
    return BatteryOut(
        id=bat.id,
        organization_id=bat.organization_id,
        serial_number=bat.serial_number,
        qr_code=bat.qr_code,
        battery_type=bat.battery_type,
    )


@router.get("/batteries/{battery_id}", response_model=BatteryOut)
def get_battery(
    battery_id: uuid.UUID,
    org_ctx: OrgContext = Depends(require_permission("battery:read")),
    db: Session = Depends(get_db),
) -> BatteryOut:
    bat = db.scalar(
        select(Battery).where(
            Battery.id == battery_id,
            Battery.organization_id == org_ctx.organization_id,
        )
    )
    if bat is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Battery not found")
    return BatteryOut(
        id=bat.id,
        organization_id=bat.organization_id,
        serial_number=bat.serial_number,
        qr_code=bat.qr_code,
        battery_type=bat.battery_type,
    )
