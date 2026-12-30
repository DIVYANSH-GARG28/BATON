import uuid
from typing import Any, Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.permissions import OrgContext
from app.models.ai_ops import ApprovalRequest
from app.models.custody import Battery, CustodyEvent, CustodyRecord
from app.models.enums import ApprovalStatus
from app.models.handover import BatteryConditionReport, Handover, HandoverAcknowledgment
from app.models.incidents import CustodyGap, EvidenceFile, Incident, InvestigationStep, ReconciliationSession


def tool_get_incident_details(db: Session, org_ctx: OrgContext, args: dict[str, Any]) -> dict:
    inc_id = uuid.UUID(args["incident_id"])
    inc = db.scalar(
        select(Incident).where(Incident.id == inc_id, Incident.organization_id == org_ctx.organization_id)
    )
    if inc is None:
        return {"error": "Incident not found in organisation"}
    return {
        "id": str(inc.id),
        "battery_id": str(inc.battery_id),
        "incident_type": inc.incident_type.value,
        "severity": inc.severity.value,
        "status": inc.status.value,
        "detected_source": inc.detected_source,
    }


def tool_get_battery_history(db: Session, org_ctx: OrgContext, args: dict[str, Any]) -> dict:
    bat_id = uuid.UUID(args["battery_id"])
    bat = db.scalar(
        select(Battery).where(Battery.id == bat_id, Battery.organization_id == org_ctx.organization_id)
    )
    if bat is None:
        return {"error": "Battery not found in organisation"}
    events = db.scalars(
        select(CustodyEvent).where(CustodyEvent.battery_id == bat.id).order_by(CustodyEvent.created_at.desc())
    ).all()
    return {
        "battery_id": str(bat.id),
        "serial_number": bat.serial_number,
        "lifecycle_status": bat.lifecycle_status.value,
        "event_count": len(events),
        "events": [{"id": str(e.id), "event_type": e.event_type} for e in events[:20]],
    }


def tool_get_handover_details(db: Session, org_ctx: OrgContext, args: dict[str, Any]) -> dict:
    h_id = uuid.UUID(args["handover_id"])
    h = db.scalar(
        select(Handover).where(Handover.id == h_id, Handover.organization_id == org_ctx.organization_id)
    )
    if h is None:
        return {"error": "Handover not found in organisation"}
    acks = db.scalars(select(HandoverAcknowledgment).where(HandoverAcknowledgment.handover_id == h.id)).all()
    return {
        "id": str(h.id),
        "status": h.status.value,
        "risk_level": h.risk_level.value,
        "acks": [{"role": a.role_at_ack, "user_id": str(a.user_id)} for a in acks],
    }


def tool_get_station_events(db: Session, org_ctx: OrgContext, args: dict[str, Any]) -> dict:
    st_id = uuid.UUID(args["station_id"])
    recs = db.scalars(
        select(ReconciliationSession).where(
            ReconciliationSession.station_id == st_id,
            ReconciliationSession.organization_id == org_ctx.organization_id,
        )
    ).all()
    return {
        "station_id": str(st_id),
        "reconciliations": [{"id": str(r.id), "status": r.status.value} for r in recs[:20]],
    }


def tool_get_evidence_metadata(db: Session, org_ctx: OrgContext, args: dict[str, Any]) -> dict:
    ev_id = uuid.UUID(args["evidence_id"])
    ev = db.scalar(
        select(EvidenceFile).where(
            EvidenceFile.id == ev_id, EvidenceFile.organization_id == org_ctx.organization_id
        )
    )
    if ev is None:
        return {"error": "Evidence not found in organisation"}
    return {
        "id": str(ev.id),
        "file_name": ev.file_name,
        "content_type": ev.content_type,
        "checksum_sha256": ev.checksum_sha256,
    }


def tool_compare_claims(db: Session, org_ctx: OrgContext, args: dict[str, Any]) -> dict:
    bat_id = uuid.UUID(args["battery_id"])
    bat = db.scalar(
        select(Battery).where(Battery.id == bat_id, Battery.organization_id == org_ctx.organization_id)
    )
    if bat is None:
        return {"error": "Battery not found"}
    custody = (
        db.scalar(select(CustodyRecord).where(CustodyRecord.id == bat.current_custody_id))
        if bat.current_custody_id
        else None
    )
    return {
        "recorded_custody_id": str(custody.id) if custody else None,
        "recorded_holder_type": custody.holder_type.value if custody else None,
    }


def tool_identify_evidence_gaps(db: Session, org_ctx: OrgContext, args: dict[str, Any]) -> dict:
    bat_id = uuid.UUID(args["battery_id"])
    gaps = db.scalars(
        select(CustodyGap).where(
            CustodyGap.battery_id == bat_id, CustodyGap.organization_id == org_ctx.organization_id
        )
    ).all()
    return {
        "gaps": [
            {"id": str(g.id), "gap_type": g.gap_type.value, "status": g.status.value}
            for g in gaps
        ]
    }


def tool_create_investigation_step(db: Session, org_ctx: OrgContext, args: dict[str, Any]) -> dict:
    inc_id = uuid.UUID(args["incident_id"])
    inc = db.scalar(
        select(Incident).where(Incident.id == inc_id, Incident.organization_id == org_ctx.organization_id)
    )
    if inc is None:
        return {"error": "Incident not found"}
    step = InvestigationStep(
        incident_id=inc.id,
        created_by=org_ctx.user.id,
        step_type="AI_INVESTIGATION_STEP",
        summary=str(args["summary"])[:1000],
        status="COMPLETED",
    )
    db.add(step)
    db.flush()
    return {"step_id": str(step.id)}


def tool_request_human_approval(db: Session, org_ctx: OrgContext, args: dict[str, Any]) -> dict:
    inc_id = uuid.UUID(args["incident_id"])
    inc = db.scalar(
        select(Incident).where(Incident.id == inc_id, Incident.organization_id == org_ctx.organization_id)
    )
    if inc is None:
        return {"error": "Incident not found"}
    req = ApprovalRequest(
        organization_id=org_ctx.organization_id,
        agent_run_id=uuid.UUID(args["agent_run_id"]) if args.get("agent_run_id") else None,
        incident_id=inc.id,
        action_type=str(args["action_type"]),
        payload_json=dict(args.get("payload", {})),
        status=ApprovalStatus.PENDING,
    )
    db.add(req)
    db.flush()
    return {"approval_request_id": str(req.id), "status": "PENDING"}


TOOL_REGISTRY: dict[str, Callable[[Session, OrgContext, dict[str, Any]], dict]] = {
    "get_incident_details": tool_get_incident_details,
    "get_battery_history": tool_get_battery_history,
    "get_handover_details": tool_get_handover_details,
    "get_station_events": tool_get_station_events,
    "get_evidence_metadata": tool_get_evidence_metadata,
    "compare_claims": tool_compare_claims,
    "identify_evidence_gaps": tool_identify_evidence_gaps,
    "create_investigation_step": tool_create_investigation_step,
    "request_human_approval": tool_request_human_approval,
}
