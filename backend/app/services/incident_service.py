import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.permissions import OrgContext
from app.models.custody import Battery
from app.models.enums import IncidentStatus
from app.models.incidents import Incident, IncidentAction, InvestigationStep
from app.models.reliability import AuditLog
from app.schemas.incidents import (
    IncidentActionRequest,
    IncidentCreateRequest,
    IncidentOut,
    InvestigationStepRequest,
)


def _to_incident_out(inc: Incident) -> IncidentOut:
    return IncidentOut(
        id=inc.id,
        organization_id=inc.organization_id,
        battery_id=inc.battery_id,
        incident_type=inc.incident_type,
        severity=inc.severity,
        status=inc.status,
        detected_source=inc.detected_source,
        resolution=inc.resolution,
        created_at=inc.created_at,
        resolved_at=inc.resolved_at,
    )


def create_incident(db: Session, org_ctx: OrgContext, payload: IncidentCreateRequest) -> IncidentOut:
    bat = db.scalar(
        select(Battery).where(
            Battery.id == payload.battery_id,
            Battery.organization_id == org_ctx.organization_id,
        )
    )
    if bat is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Battery not found")

    inc = Incident(
        organization_id=org_ctx.organization_id,
        battery_id=bat.id,
        incident_type=payload.incident_type,
        severity=payload.severity,
        status=IncidentStatus.OPEN,
        detected_source=payload.detected_source,
    )
    db.add(inc)
    db.flush()

    db.add(
        AuditLog(
            organization_id=org_ctx.organization_id,
            actor_user_id=org_ctx.user.id,
            action="INCIDENT_CREATED",
            entity_type="INCIDENT",
            entity_id=inc.id,
            after_state={"type": inc.incident_type.value, "severity": inc.severity.value},
        )
    )
    db.commit()
    db.refresh(inc)
    return _to_incident_out(inc)


def list_incidents(db: Session, org_ctx: OrgContext) -> list[IncidentOut]:
    rows = db.scalars(
        select(Incident)
        .where(Incident.organization_id == org_ctx.organization_id)
        .order_by(Incident.created_at.desc())
    ).all()
    return [_to_incident_out(r) for r in rows]


def get_incident(db: Session, org_ctx: OrgContext, incident_id: uuid.UUID) -> IncidentOut:
    inc = db.scalar(
        select(Incident).where(
            Incident.id == incident_id,
            Incident.organization_id == org_ctx.organization_id,
        )
    )
    if inc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
    if inc.status in {IncidentStatus.RESOLVED, IncidentStatus.CLOSED}:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cannot modify resolved incident")
    return _to_incident_out(inc)


def add_action(
    db: Session, org_ctx: OrgContext, incident_id: uuid.UUID, payload: IncidentActionRequest
) -> dict:
    inc = db.scalar(
        select(Incident).where(
            Incident.id == incident_id,
            Incident.organization_id == org_ctx.organization_id,
        )
    )
    if inc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
    if inc.status in {IncidentStatus.RESOLVED, IncidentStatus.CLOSED}:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cannot modify resolved incident")

    act = IncidentAction(
        incident_id=inc.id,
        actor_user_id=org_ctx.user.id,
        action_type=payload.action_type,
        notes=payload.notes,
    )
    db.add(act)
    if inc.status == IncidentStatus.OPEN:
        inc.status = IncidentStatus.INVESTIGATING
    db.commit()
    db.refresh(act)
    return {"id": str(act.id), "action_type": act.action_type}


def add_investigation_step(
    db: Session, org_ctx: OrgContext, incident_id: uuid.UUID, payload: InvestigationStepRequest
) -> dict:
    inc = db.scalar(
        select(Incident).where(
            Incident.id == incident_id,
            Incident.organization_id == org_ctx.organization_id,
        )
    )
    if inc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
    if inc.status in {IncidentStatus.RESOLVED, IncidentStatus.CLOSED}:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cannot modify resolved incident")

    step = InvestigationStep(
        incident_id=inc.id,
        created_by=org_ctx.user.id,
        step_type=payload.step_type,
        summary=payload.summary,
        status=payload.status,
    )
    db.add(step)
    db.commit()
    db.refresh(step)
    return {"id": str(step.id), "step_type": step.step_type, "status": step.status}


def resolve_incident(
    db: Session, org_ctx: OrgContext, incident_id: uuid.UUID, resolution: str
) -> IncidentOut:
    inc = db.scalar(
        select(Incident)
        .where(
            Incident.id == incident_id,
            Incident.organization_id == org_ctx.organization_id,
        )
        .with_for_update()
    )
    if inc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
    if inc.status in {IncidentStatus.RESOLVED, IncidentStatus.CLOSED}:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cannot modify resolved incident")
    if inc.status in {IncidentStatus.RESOLVED, IncidentStatus.CLOSED}:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Incident already resolved")

    inc.status = IncidentStatus.RESOLVED
    inc.resolution = resolution
    inc.resolved_at = datetime.now(timezone.utc)

    db.add(
        AuditLog(
            organization_id=org_ctx.organization_id,
            actor_user_id=org_ctx.user.id,
            action="INCIDENT_RESOLVED",
            entity_type="INCIDENT",
            entity_id=inc.id,
            after_state={"resolution": resolution},
        )
    )
    db.commit()
    db.refresh(inc)
    return _to_incident_out(inc)
