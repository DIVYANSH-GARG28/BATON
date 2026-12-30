import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.custody import Battery, CustodyRecord
from app.models.enums import (
    GapType,
    HandoverStatus,
    HolderType,
    IncidentSeverity,
    ReconciliationStatus,
)
from app.models.handover import (
    BatteryConditionReport,
    Handover,
    HandoverAcknowledgment,
)
from app.models.identity import OrganizationMembership
from app.models.incidents import ReconciliationSession


@dataclass(frozen=True)
class GapCandidate:
    gap_type: GapType
    battery_id: uuid.UUID
    handover_id: uuid.UUID | None
    incident_id: uuid.UUID | None
    severity: IncidentSeverity
    detection_reason: str
    source_references: dict


def detect_gaps_for_org(
    db: Session,
    organization_id: uuid.UUID,
    battery_id: uuid.UUID | None = None,
) -> list[GapCandidate]:
    """Pure deterministic rule evaluation for all 4 gap types."""
    candidates: list[GapCandidate] = []
    now = datetime.now(timezone.utc)

    h_stmt = select(Handover).where(Handover.organization_id == organization_id)
    if battery_id is not None:
        h_stmt = h_stmt.where(Handover.battery_id == battery_id)
    handovers = db.scalars(h_stmt).all()

    for h in handovers:
        # 1. ACKNOWLEDGMENT_GAP (never for ACCEPTED, CANCELLED, REFUSED, or BLOCKED)
        if (
            h.status
            in {
                HandoverStatus.PENDING,
                HandoverStatus.AWAITING_VERIFICATION,
                HandoverStatus.EXPIRED,
            }
            and h.expires_at is not None
            and h.expires_at <= now
        ):
            acks = db.scalars(
                select(HandoverAcknowledgment).where(HandoverAcknowledgment.handover_id == h.id)
            ).all()
            roles = {a.role_at_ack for a in acks if a.decision == "ACKNOWLEDGED"}
            if "SENDER" not in roles or "RECEIVER" not in roles:
                candidates.append(
                    GapCandidate(
                        gap_type=GapType.ACKNOWLEDGMENT_GAP,
                        battery_id=h.battery_id,
                        handover_id=h.id,
                        incident_id=None,
                        severity=IncidentSeverity.MEDIUM,
                        detection_reason="ACKNOWLEDGMENT_WINDOW_EXPIRED_MISSING_PARTICIPANT_ACK",
                        source_references={"handover_id": str(h.id), "present_roles": sorted(roles)},
                    )
                )

        # 2. IDENTITY_GAP (proposed PERSON holder without active membership)
        if h.proposed_holder_type == HolderType.PERSON and h.proposed_holder_user_id is not None:
            mem = db.scalar(
                select(OrganizationMembership).where(
                    OrganizationMembership.organization_id == h.proposed_accountable_org_id,
                    OrganizationMembership.user_id == h.proposed_holder_user_id,
                    OrganizationMembership.is_active.is_(True),
                )
            )
            if mem is None:
                candidates.append(
                    GapCandidate(
                        gap_type=GapType.IDENTITY_GAP,
                        battery_id=h.battery_id,
                        handover_id=h.id,
                        incident_id=None,
                        severity=IncidentSeverity.HIGH,
                        detection_reason="PROPOSED_PERSON_HOLDER_MEMBERSHIP_INACTIVE_OR_MISSING",
                        source_references={
                            "handover_id": str(h.id),
                            "user_id": str(h.proposed_holder_user_id),
                        },
                    )
                )

        # 3. CONDITION_GAP (damage noted or conflicting condition grades)
        reports = db.scalars(
            select(BatteryConditionReport).where(BatteryConditionReport.handover_id == h.id)
        ).all()
        if reports:
            grades = {r.condition_grade.upper() for r in reports}
            any_damage = any(r.damage_noted for r in reports)
            if any_damage or len(grades) > 1:
                candidates.append(
                    GapCandidate(
                        gap_type=GapType.CONDITION_GAP,
                        battery_id=h.battery_id,
                        handover_id=h.id,
                        incident_id=None,
                        severity=IncidentSeverity.HIGH if any_damage else IncidentSeverity.MEDIUM,
                        detection_reason=(
                            "CONFLICTING_CONDITION_REPORTS"
                            if len(grades) > 1
                            else "DAMAGE_REPORTED_REQUIRES_INVESTIGATION"
                        ),
                        source_references={
                            "handover_id": str(h.id),
                            "grades": sorted(grades),
                        },
                    )
                )

    # 4. RECONCILIATION_GAP
    r_stmt = select(ReconciliationSession).where(
        ReconciliationSession.organization_id == organization_id,
        ReconciliationSession.status == ReconciliationStatus.MISMATCH,
    )
    if battery_id is not None:
        r_stmt = r_stmt.where(ReconciliationSession.battery_id == battery_id)
    for rec in db.scalars(r_stmt).all():
        bat = db.scalar(select(Battery).where(Battery.id == rec.battery_id))
        custody = (
            db.scalar(select(CustodyRecord).where(CustodyRecord.id == bat.current_custody_id))
            if bat and bat.current_custody_id
            else None
        )
        if rec.observed_condition and rec.observed_condition.upper() == "MISSING":
            reason = "EXPECTED_BATTERY_MISSING"
        elif rec.observed_condition and rec.observed_condition.upper() == "DUPLICATE":
            reason = "DUPLICATE_OBSERVATION"
        elif custody is None:
            reason = "CUSTODY_RECORD_CONFLICT"
        elif custody.holder_type == HolderType.STATION and custody.holder_station_id != rec.station_id:
            reason = "WRONG_STATION"
        else:
            reason = "UNEXPECTED_BATTERY_FOUND"

        candidates.append(
            GapCandidate(
                gap_type=GapType.RECONCILIATION_GAP,
                battery_id=rec.battery_id,
                handover_id=None,
                incident_id=None,
                severity=IncidentSeverity.HIGH,
                detection_reason=reason,
                source_references={"reconciliation_session_id": str(rec.id), "classification": reason},
            )
        )

    return candidates
