import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import OrgContext, require_permission
from app.schemas.handover import (
    ConditionReportRequest,
    HandoverAckRequest,
    HandoverCreateRequest,
    HandoverOut,
    VerificationSignalRequest,
)
from app.services import handover_service

router = APIRouter(prefix="/api/v1/handovers", tags=["handovers"])


@router.post("", response_model=HandoverOut, status_code=status.HTTP_201_CREATED)
def create_handover(
    payload: HandoverCreateRequest,
    org_ctx: OrgContext = Depends(require_permission("handover:initiate")),
    db: Session = Depends(get_db),
) -> HandoverOut:
    return handover_service.create_handover(db, org_ctx, payload)


@router.get("/{handover_id}", response_model=HandoverOut)
def get_handover(
    handover_id: uuid.UUID,
    org_ctx: OrgContext = Depends(require_permission("battery:read")),
    db: Session = Depends(get_db),
) -> HandoverOut:
    h = handover_service._load_handover_for_participant(db, handover_id, org_ctx)
    return handover_service._to_handover_out(h)


@router.post("/{handover_id}/acknowledge", response_model=HandoverOut)
def acknowledge_handover(
    handover_id: uuid.UUID,
    payload: HandoverAckRequest,
    org_ctx: OrgContext = Depends(require_permission("handover:acknowledge")),
    db: Session = Depends(get_db),
) -> HandoverOut:
    return handover_service.acknowledge_handover(db, org_ctx, handover_id, payload.notes)


@router.post("/{handover_id}/refuse", response_model=HandoverOut)
def refuse_handover(
    handover_id: uuid.UUID,
    org_ctx: OrgContext = Depends(require_permission("handover:acknowledge")),
    db: Session = Depends(get_db),
) -> HandoverOut:
    return handover_service.refuse_handover(db, org_ctx, handover_id)


@router.post("/{handover_id}/cancel", response_model=HandoverOut)
def cancel_handover(
    handover_id: uuid.UUID,
    org_ctx: OrgContext = Depends(require_permission("handover:initiate")),
    db: Session = Depends(get_db),
) -> HandoverOut:
    return handover_service.cancel_handover(db, org_ctx, handover_id)


@router.post("/{handover_id}/signals")
def add_signal(
    handover_id: uuid.UUID,
    payload: VerificationSignalRequest,
    org_ctx: OrgContext = Depends(require_permission("handover:acknowledge")),
    db: Session = Depends(get_db),
) -> dict:
    return handover_service.add_verification_signal(db, org_ctx, handover_id, payload)


@router.post("/{handover_id}/condition-reports")
def add_condition_report(
    handover_id: uuid.UUID,
    payload: ConditionReportRequest,
    org_ctx: OrgContext = Depends(require_permission("handover:acknowledge")),
    db: Session = Depends(get_db),
) -> dict:
    return handover_service.add_condition_report(db, org_ctx, handover_id, payload)


@router.post("/{handover_id}/accept", response_model=HandoverOut)
def accept_handover(
    handover_id: uuid.UUID,
    org_ctx: OrgContext = Depends(require_permission("handover:acknowledge")),
    db: Session = Depends(get_db),
) -> HandoverOut:
    return handover_service.accept_handover(db, org_ctx, handover_id)
