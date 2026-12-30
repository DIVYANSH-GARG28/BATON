import uuid

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import OrgContext, require_permission
from app.schemas.incidents import EvidenceOut
from app.services import evidence_service

router = APIRouter(prefix="/api/v1/evidence", tags=["evidence"])


class EvidenceUploadJsonRequest(BaseModel):
    file_name: str
    content_type: str = "application/octet-stream"
    content_utf8: str
    entity_type: str | None = None
    entity_id: uuid.UUID | None = None


@router.post("", response_model=EvidenceOut, status_code=status.HTTP_201_CREATED)
def upload_evidence(
    payload: EvidenceUploadJsonRequest,
    org_ctx: OrgContext = Depends(require_permission("incident:write")),
    db: Session = Depends(get_db),
) -> EvidenceOut:
    return evidence_service.upload_evidence(
        db=db,
        org_ctx=org_ctx,
        file_name=payload.file_name,
        content_type=payload.content_type,
        data=payload.content_utf8.encode("utf-8"),
        entity_type=payload.entity_type,
        entity_id=payload.entity_id,
    )


@router.get("", response_model=list[EvidenceOut])
def list_evidence(
    incident_id: uuid.UUID | None = Query(default=None),
    handover_id: uuid.UUID | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    org_ctx: OrgContext = Depends(require_permission("incident:read")),
    db: Session = Depends(get_db),
) -> list[EvidenceOut]:
    return evidence_service.list_evidence(
        db, org_ctx, incident_id=incident_id, handover_id=handover_id, limit=limit, offset=offset
    )


@router.get("/{evidence_id}", response_model=EvidenceOut)
def get_evidence(
    evidence_id: uuid.UUID,
    org_ctx: OrgContext = Depends(require_permission("incident:read")),
    db: Session = Depends(get_db),
) -> EvidenceOut:
    return evidence_service.get_evidence(db, org_ctx, evidence_id)
