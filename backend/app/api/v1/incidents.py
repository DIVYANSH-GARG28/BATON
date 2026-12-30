import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import OrgContext, require_permission
from app.schemas.incidents import (
    IncidentActionRequest,
    IncidentCreateRequest,
    IncidentOut,
    IncidentResolveRequest,
    InvestigationStepRequest,
)
from app.services import incident_service

router = APIRouter(prefix="/api/v1/incidents", tags=["incidents"])


@router.post("", response_model=IncidentOut, status_code=status.HTTP_201_CREATED)
def create_incident(
    payload: IncidentCreateRequest,
    org_ctx: OrgContext = Depends(require_permission("incident:write")),
    db: Session = Depends(get_db),
) -> IncidentOut:
    return incident_service.create_incident(db, org_ctx, payload)


@router.get("", response_model=list[IncidentOut])
def list_incidents(
    org_ctx: OrgContext = Depends(require_permission("incident:read")),
    db: Session = Depends(get_db),
) -> list[IncidentOut]:
    return incident_service.list_incidents(db, org_ctx)


@router.get("/{incident_id}", response_model=IncidentOut)
def get_incident(
    incident_id: uuid.UUID,
    org_ctx: OrgContext = Depends(require_permission("incident:read")),
    db: Session = Depends(get_db),
) -> IncidentOut:
    return incident_service.get_incident(db, org_ctx, incident_id)


@router.post("/{incident_id}/actions")
def add_action(
    incident_id: uuid.UUID,
    payload: IncidentActionRequest,
    org_ctx: OrgContext = Depends(require_permission("incident:write")),
    db: Session = Depends(get_db),
) -> dict:
    return incident_service.add_action(db, org_ctx, incident_id, payload)


@router.post("/{incident_id}/investigation-steps")
def add_investigation_step(
    incident_id: uuid.UUID,
    payload: InvestigationStepRequest,
    org_ctx: OrgContext = Depends(require_permission("incident:write")),
    db: Session = Depends(get_db),
) -> dict:
    return incident_service.add_investigation_step(db, org_ctx, incident_id, payload)


@router.post("/{incident_id}/resolve", response_model=IncidentOut)
def resolve_incident(
    incident_id: uuid.UUID,
    payload: IncidentResolveRequest,
    org_ctx: OrgContext = Depends(require_permission("incident:resolve")),
    db: Session = Depends(get_db),
) -> IncidentOut:
    return incident_service.resolve_incident(db, org_ctx, incident_id, payload.resolution)
