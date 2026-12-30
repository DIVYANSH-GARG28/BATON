import uuid

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import OrgContext, require_permission
from app.models.enums import GapStatus, GapType
from app.services import gap_service

router = APIRouter(prefix="/api/v1/gaps", tags=["gaps"])


class GapResolveRequest(BaseModel):
    resolution_notes: str = Field(min_length=1)


@router.get("")
def list_gaps(
    status_filter: GapStatus | None = Query(default=None),
    gap_type: GapType | None = Query(default=None),
    org_ctx: OrgContext = Depends(require_permission("incident:read")),
    db: Session = Depends(get_db),
) -> list[dict]:
    return gap_service.list_gaps(db, org_ctx, status_filter=status_filter, gap_type=gap_type)


@router.get("/{gap_id}")
def get_gap(
    gap_id: uuid.UUID,
    org_ctx: OrgContext = Depends(require_permission("incident:read")),
    db: Session = Depends(get_db),
) -> dict:
    return gap_service.get_gap(db, org_ctx, gap_id)


@router.post("/detect")
def detect_gaps(
    battery_id: uuid.UUID | None = Query(default=None),
    org_ctx: OrgContext = Depends(require_permission("incident:write")),
    db: Session = Depends(get_db),
) -> list[dict]:
    return gap_service.run_gap_detection(db, org_ctx, battery_id=battery_id)


@router.post("/{gap_id}/resolve")
def resolve_gap(
    gap_id: uuid.UUID,
    payload: GapResolveRequest,
    org_ctx: OrgContext = Depends(require_permission("incident:resolve")),
    db: Session = Depends(get_db),
) -> dict:
    return gap_service.resolve_gap(db, org_ctx, gap_id, payload.resolution_notes)
