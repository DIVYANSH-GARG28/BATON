import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.permissions import OrgContext
from app.models.enums import GapStatus, GapType
from app.models.incidents import CustodyGap
from app.models.reliability import AuditLog
from app.services.gap_rules import detect_gaps_for_org


def _to_gap_dict(g: CustodyGap) -> dict:
    return {
        "id": str(g.id),
        "organization_id": str(g.organization_id),
        "battery_id": str(g.battery_id),
        "handover_id": str(g.handover_id) if g.handover_id else None,
        "incident_id": str(g.incident_id) if g.incident_id else None,
        "gap_type": g.gap_type.value,
        "severity": g.severity.value,
        "status": g.status.value,
        "detection_reason": g.detection_reason,
        "source_references": g.source_references,
        "detected_at": g.detected_at.isoformat(),
        "resolved_at": g.resolved_at.isoformat() if g.resolved_at else None,
    }


def run_gap_detection(
    db: Session,
    org_ctx: OrgContext,
    battery_id: uuid.UUID | None = None,
) -> list[dict]:
    candidates = detect_gaps_for_org(db, org_ctx.organization_id, battery_id=battery_id)
    created: list[CustodyGap] = []

    for c in candidates:
        gap = CustodyGap(
            organization_id=org_ctx.organization_id,
            battery_id=c.battery_id,
            handover_id=c.handover_id,
            incident_id=c.incident_id,
            gap_type=c.gap_type,
            severity=c.severity,
            status=GapStatus.OPEN,
            detection_reason=c.detection_reason,
            source_references=c.source_references,
        )
        try:
            with db.begin_nested():
                db.add(gap)
                db.flush()
            created.append(gap)
        except IntegrityError:
            # Active gap for this exact condition already exists (idempotent)
            pass

    if created:
        db.add(
            AuditLog(
                organization_id=org_ctx.organization_id,
                actor_user_id=org_ctx.user.id,
                action="CUSTODY_GAPS_DETECTED",
                entity_type="CUSTODY_GAP",
                entity_id=created[0].id,
                after_state={"count": len(created)},
            )
        )
    db.commit()
    return [_to_gap_dict(g) for g in created]


def list_gaps(
    db: Session,
    org_ctx: OrgContext,
    status_filter: GapStatus | None = None,
    gap_type: GapType | None = None,
) -> list[dict]:
    stmt = select(CustodyGap).where(CustodyGap.organization_id == org_ctx.organization_id)
    if status_filter is not None:
        stmt = stmt.where(CustodyGap.status == status_filter)
    if gap_type is not None:
        stmt = stmt.where(CustodyGap.gap_type == gap_type)
    rows = db.scalars(stmt.order_by(CustodyGap.detected_at.desc())).all()
    return [_to_gap_dict(g) for g in rows]


def get_gap(db: Session, org_ctx: OrgContext, gap_id: uuid.UUID) -> dict:
    g = db.scalar(
        select(CustodyGap).where(
            CustodyGap.id == gap_id,
            CustodyGap.organization_id == org_ctx.organization_id,
        )
    )
    if g is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Custody gap not found")
    return _to_gap_dict(g)


def resolve_gap(
    db: Session,
    org_ctx: OrgContext,
    gap_id: uuid.UUID,
    resolution_notes: str,
) -> dict:
    g = db.scalar(
        select(CustodyGap)
        .where(
            CustodyGap.id == gap_id,
            CustodyGap.organization_id == org_ctx.organization_id,
        )
        .with_for_update()
    )
    if g is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Custody gap not found")
    if g.status != GapStatus.OPEN:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Gap is not OPEN")

    g.status = GapStatus.RESOLVED
    g.resolved_at = datetime.now(timezone.utc)
    db.add(
        AuditLog(
            organization_id=org_ctx.organization_id,
            actor_user_id=org_ctx.user.id,
            action="CUSTODY_GAP_RESOLVED",
            entity_type="CUSTODY_GAP",
            entity_id=g.id,
            after_state={"resolution_notes": resolution_notes},
        )
    )
    db.commit()
    db.refresh(g)
    return _to_gap_dict(g)
