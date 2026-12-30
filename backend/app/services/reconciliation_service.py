from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.permissions import OrgContext
from app.models.custody import Battery, CustodyRecord
from app.models.enums import (
    GapStatus,
    GapType,
    HolderType,
    IncidentSeverity,
    IncidentStatus,
    IncidentType,
    ReconciliationStatus,
    UserRole,
)
from app.models.identity import Station, StationAssignment
from app.models.incidents import CustodyGap, Incident, ReconciliationSession
from app.models.reliability import AuditLog
from app.schemas.incidents import ReconciliationCreateRequest, ReconciliationOut


def submit_reconciliation(
    db: Session, org_ctx: OrgContext, payload: ReconciliationCreateRequest
) -> ReconciliationOut:
    station = db.scalar(
        select(Station).where(
            Station.id == payload.station_id,
            Station.organization_id == org_ctx.organization_id,
        )
    )
    if station is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Station not found")

    if org_ctx.membership.role == UserRole.STATION_OPERATOR:
        assigned = db.scalar(
            select(StationAssignment).where(
                StationAssignment.organization_id == org_ctx.organization_id,
                StationAssignment.station_id == station.id,
                StationAssignment.user_id == org_ctx.user.id,
                StationAssignment.is_active.is_(True),
            )
        )
        if assigned is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Operator is not assigned to this station",
            )

    bat = db.scalar(
        select(Battery).where(
            Battery.id == payload.battery_id,
            Battery.organization_id == org_ctx.organization_id,
        )
    )
    if bat is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Battery not found")

    custody = None
    if bat.current_custody_id is not None:
        custody = db.scalar(select(CustodyRecord).where(CustodyRecord.id == bat.current_custody_id))

    is_match = (
        custody is not None
        and custody.holder_type == HolderType.STATION
        and custody.holder_station_id == station.id
    )

    rec = ReconciliationSession(
        organization_id=org_ctx.organization_id,
        station_id=station.id,
        battery_id=bat.id,
        conducted_by=org_ctx.user.id,
        status=ReconciliationStatus.MATCHED if is_match else ReconciliationStatus.MISMATCH,
        observed_condition=payload.observed_condition,
        notes=payload.notes,
    )
    db.add(rec)
    db.flush()

    incident_id = None
    gap_id = None
    if not is_match:
        inc = Incident(
            organization_id=org_ctx.organization_id,
            battery_id=bat.id,
            incident_type=IncidentType.RECONCILIATION_MISMATCH,
            severity=IncidentSeverity.HIGH,
            status=IncidentStatus.OPEN,
            detected_source="PHYSICAL_RECONCILIATION",
        )
        db.add(inc)
        db.flush()
        incident_id = inc.id

        # Check if an OPEN RECONCILIATION_GAP already exists for this battery
        existing_gap = db.scalar(
            select(CustodyGap).where(
                CustodyGap.battery_id == bat.id,
                CustodyGap.gap_type == GapType.RECONCILIATION_GAP,
                CustodyGap.status == GapStatus.OPEN,
                CustodyGap.handover_id.is_(None),
                CustodyGap.incident_id == inc.id,
            )
        )
        if existing_gap is None:
            gap = CustodyGap(
                organization_id=org_ctx.organization_id,
                battery_id=bat.id,
                incident_id=inc.id,
                gap_type=GapType.RECONCILIATION_GAP,
                severity=IncidentSeverity.HIGH,
                status=GapStatus.OPEN,
                detection_reason=f"Battery physically observed at station {station.code} but recorded custody differs",
                source_references={"reconciliation_session_id": str(rec.id)},
            )
            db.add(gap)
            db.flush()
            gap_id = gap.id

    db.add(
        AuditLog(
            organization_id=org_ctx.organization_id,
            actor_user_id=org_ctx.user.id,
            action="RECONCILIATION_SUBMITTED",
            entity_type="RECONCILIATION_SESSION",
            entity_id=rec.id,
            after_state={"status": rec.status.value, "incident_id": str(incident_id) if incident_id else None},
        )
    )
    db.commit()
    db.refresh(rec)

    return ReconciliationOut(
        id=rec.id,
        organization_id=rec.organization_id,
        station_id=rec.station_id,
        battery_id=rec.battery_id,
        conducted_by=rec.conducted_by,
        status=rec.status,
        observed_condition=rec.observed_condition,
        notes=rec.notes,
        incident_id=incident_id,
        gap_id=gap_id,
    )
