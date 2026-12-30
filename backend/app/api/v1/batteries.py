import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import OrgContext, require_permission
from app.models.enums import BatteryLifecycleStatus
from app.schemas.battery import (
    BatteryCreateRequest,
    BatteryLifecycleUpdateRequest,
    BatteryOut,
    CustodyTransitionRequest,
)
from app.services import battery_service, custody_service

router = APIRouter(prefix="/api/v1/batteries", tags=["batteries"])


@router.post("", response_model=BatteryOut, status_code=status.HTTP_201_CREATED)
def register_battery(
    payload: BatteryCreateRequest,
    org_ctx: OrgContext = Depends(require_permission("battery:write")),
    db: Session = Depends(get_db),
) -> BatteryOut:
    return battery_service.register_battery(db, org_ctx.organization_id, org_ctx.user.id, payload)


@router.get("", response_model=list[BatteryOut])
def list_batteries(
    lifecycle_status: BatteryLifecycleStatus | None = Query(default=None),
    search: str | None = Query(default=None),
    org_ctx: OrgContext = Depends(require_permission("battery:read")),
    db: Session = Depends(get_db),
) -> list[BatteryOut]:
    return battery_service.list_batteries(
        db, org_ctx.organization_id, lifecycle_status=lifecycle_status, search=search
    )


@router.get("/by-qr/{qr_code}", response_model=BatteryOut)
def get_battery_by_qr(
    qr_code: str,
    org_ctx: OrgContext = Depends(require_permission("battery:read")),
    db: Session = Depends(get_db),
) -> BatteryOut:
    return battery_service.get_battery_detail(db, org_ctx.organization_id, qr_code=qr_code)


@router.get("/{battery_id}", response_model=BatteryOut)
def get_battery(
    battery_id: uuid.UUID,
    org_ctx: OrgContext = Depends(require_permission("battery:read")),
    db: Session = Depends(get_db),
) -> BatteryOut:
    return battery_service.get_battery_detail(db, org_ctx.organization_id, battery_id=battery_id)


@router.patch("/{battery_id}/lifecycle", response_model=BatteryOut)
def update_lifecycle(
    battery_id: uuid.UUID,
    payload: BatteryLifecycleUpdateRequest,
    org_ctx: OrgContext = Depends(require_permission("battery:write")),
    db: Session = Depends(get_db),
) -> BatteryOut:
    return battery_service.update_battery_lifecycle(
        db, org_ctx.organization_id, org_ctx.user.id, battery_id, payload.lifecycle_status
    )


@router.get("/{battery_id}/custody-history")
def get_custody_history(
    battery_id: uuid.UUID,
    org_ctx: OrgContext = Depends(require_permission("battery:read")),
    db: Session = Depends(get_db),
) -> dict:
    return battery_service.get_custody_history(db, org_ctx.organization_id, battery_id)


@router.post("/{battery_id}/custody/admin-recovery", response_model=BatteryOut)
def admin_recovery_custody(
    battery_id: uuid.UUID,
    payload: CustodyTransitionRequest,
    org_ctx: OrgContext = Depends(require_permission("org:manage")),
    db: Session = Depends(get_db),
) -> BatteryOut:
    """Controlled administrative/recovery custody assignment (e.g., initial commissioning)."""
    return custody_service.transition_custody(
        db, org_ctx.organization_id, org_ctx.user.id, battery_id, payload
    )
