import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import OrgContext, require_permission
from app.models.enums import ApprovalStatus
from app.services import investigation_service

router = APIRouter(prefix="/api/v1/investigations", tags=["investigations"])


class ApprovalReviewRequest(BaseModel):
    decision: ApprovalStatus
    expected_action_type: str
    expected_payload: dict


@router.post("/incidents/{incident_id}/run")
def run_investigation(
    incident_id: uuid.UUID,
    org_ctx: OrgContext = Depends(require_permission("investigation:run")),
    db: Session = Depends(get_db),
) -> dict:
    return investigation_service.run_investigation(db, org_ctx, incident_id)


@router.get("/runs/{run_id}")
def get_run(
    run_id: uuid.UUID,
    org_ctx: OrgContext = Depends(require_permission("incident:read")),
    db: Session = Depends(get_db),
) -> dict:
    return investigation_service.get_run(db, org_ctx, run_id)


@router.get("/approvals")
def list_approvals(
    org_ctx: OrgContext = Depends(require_permission("incident:read")),
    db: Session = Depends(get_db),
) -> list[dict]:
    return investigation_service.list_approvals(db, org_ctx)


@router.post("/approvals/{approval_id}/review")
def review_approval(
    approval_id: uuid.UUID,
    payload: ApprovalReviewRequest,
    org_ctx: OrgContext = Depends(require_permission("investigation:approve")),
    db: Session = Depends(get_db),
) -> dict:
    return investigation_service.review_approval(
        db,
        org_ctx,
        approval_id,
        payload.decision,
        payload.expected_action_type,
        payload.expected_payload,
    )
