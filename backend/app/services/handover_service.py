import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.permissions import OrgContext
from app.models.custody import Battery, CustodyRecord
from app.models.enums import (
    CustodyStatus,
    HandoverStatus,
    HolderType,
    RiskLevel,
    SignalResult,
    SignalType,
    UserRole,
)
from app.models.handover import (
    BatteryConditionReport,
    Handover,
    HandoverAcknowledgment,
    VerificationSignal,
)
from app.models.identity import OrganizationMembership, Station, StationAssignment
from app.models.reliability import AuditLog, IdempotencyRecord
from app.schemas.battery import CustodyTransitionRequest
from app.schemas.handover import (
    ConditionReportRequest,
    HandoverCreateRequest,
    HandoverOut,
    VerificationSignalRequest,
)
from app.services import custody_service
from app.services.risk_service import evaluate_handover_risk


def _to_handover_out(h: Handover) -> HandoverOut:
    return HandoverOut(
        id=h.id,
        organization_id=h.organization_id,
        battery_id=h.battery_id,
        initiator_user_id=h.initiator_user_id,
        from_custody_id=h.from_custody_id,
        proposed_holder_type=h.proposed_holder_type,
        proposed_holder_user_id=h.proposed_holder_user_id,
        proposed_holder_station_id=h.proposed_holder_station_id,
        proposed_accountable_org_id=h.proposed_accountable_org_id,
        proposed_fleet_id=h.proposed_fleet_id,
        proposed_vehicle_id=h.proposed_vehicle_id,
        status=h.status,
        risk_score=h.risk_score,
        risk_level=h.risk_level,
        idempotency_key=h.idempotency_key,
        expires_at=h.expires_at,
    )


def _hash_request(payload: HandoverCreateRequest) -> str:
    canonical = json.dumps(payload.model_dump(mode="json"), sort_keys=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _load_handover_for_participant(
    db: Session, handover_id: uuid.UUID, org_ctx: OrgContext
) -> Handover:
    h = db.scalar(select(Handover).where(Handover.id == handover_id))
    if h is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Handover not found")

    from_custody = db.scalar(select(CustodyRecord).where(CustodyRecord.id == h.from_custody_id))
    allowed_orgs = {h.organization_id, h.proposed_accountable_org_id}
    if from_custody is not None:
        allowed_orgs.add(from_custody.accountable_org_id)

    if org_ctx.organization_id not in allowed_orgs:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Handover not found")
    return h


def create_handover(
    db: Session, org_ctx: OrgContext, payload: HandoverCreateRequest
) -> HandoverOut:
    req_hash = _hash_request(payload)
    existing_idem = db.scalar(
        select(IdempotencyRecord).where(
            IdempotencyRecord.organization_id == org_ctx.organization_id,
            IdempotencyRecord.operation_scope == "HANDOVER_CREATE",
            IdempotencyRecord.idempotency_key == payload.idempotency_key,
        )
    )
    if existing_idem is not None:
        if existing_idem.request_hash != req_hash:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Idempotency key reused with different request payload",
            )
        h_existing = db.scalar(
            select(Handover).where(
                Handover.organization_id == org_ctx.organization_id,
                Handover.idempotency_key == payload.idempotency_key,
            )
        )
        if h_existing is not None:
            return _to_handover_out(h_existing)

    bat = db.scalar(select(Battery).where(Battery.id == payload.battery_id))
    if bat is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Battery not found")

    if bat.current_custody_id is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Battery has no active custody record",
        )
    from_custody = db.scalar(
        select(CustodyRecord).where(
            CustodyRecord.id == bat.current_custody_id,
            CustodyRecord.status == CustodyStatus.ACTIVE,
        )
    )
    if from_custody is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Active custody not found")

    target_org_id = payload.proposed_accountable_org_id or org_ctx.organization_id

    # Verify initiator is either in source org or destination org
    if org_ctx.organization_id not in {from_custody.accountable_org_id, target_org_id}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Organisation is not a participant in this handover",
        )

    # Validate destination holder
    if payload.proposed_holder_type == HolderType.PERSON:
        if payload.proposed_holder_user_id is None or payload.proposed_holder_station_id is not None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="PERSON holder requires proposed_holder_user_id only",
            )
        mem = db.scalar(
            select(OrganizationMembership).where(
                OrganizationMembership.organization_id == target_org_id,
                OrganizationMembership.user_id == payload.proposed_holder_user_id,
                OrganizationMembership.is_active.is_(True),
            )
        )
        if mem is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Proposed holder user is not an active member of destination organisation",
            )
    else:
        if payload.proposed_holder_station_id is None or payload.proposed_holder_user_id is not None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="STATION holder requires proposed_holder_station_id only",
            )
        st = db.scalar(
            select(Station).where(
                Station.id == payload.proposed_holder_station_id,
                Station.organization_id == target_org_id,
                Station.is_active.is_(True),
            )
        )
        if st is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Proposed station not found in destination organisation",
            )

    risk = evaluate_handover_risk(
        battery=bat,
        from_custody=from_custody,
        proposed_holder_type=payload.proposed_holder_type,
        proposed_accountable_org_id=target_org_id,
        condition_reports=[],
    )

    initial_status = (
        HandoverStatus.BLOCKED if risk.level == RiskLevel.CRITICAL else HandoverStatus.PENDING
    )

    handover = Handover(
        organization_id=org_ctx.organization_id,
        battery_id=bat.id,
        initiator_user_id=org_ctx.user.id,
        from_custody_id=from_custody.id,
        proposed_holder_type=payload.proposed_holder_type,
        proposed_holder_user_id=payload.proposed_holder_user_id,
        proposed_holder_station_id=payload.proposed_holder_station_id,
        proposed_accountable_org_id=target_org_id,
        proposed_fleet_id=payload.proposed_fleet_id,
        proposed_vehicle_id=payload.proposed_vehicle_id,
        status=initial_status,
        risk_score=risk.score,
        risk_level=risk.level,
        idempotency_key=payload.idempotency_key,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=payload.expires_in_minutes),
    )
    db.add(handover)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        existing_idem = db.scalar(
            select(IdempotencyRecord).where(
                IdempotencyRecord.organization_id == org_ctx.organization_id,
                IdempotencyRecord.operation_scope == "HANDOVER_CREATE",
                IdempotencyRecord.idempotency_key == payload.idempotency_key,
            )
        )
        if existing_idem is not None and existing_idem.request_hash != req_hash:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Idempotency key reused with different request payload",
            )
        h_existing = db.scalar(
            select(Handover).where(
                Handover.organization_id == org_ctx.organization_id,
                Handover.idempotency_key == payload.idempotency_key,
            )
        )
        if h_existing is not None:
            return _to_handover_out(h_existing)
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Duplicate handover request")

    db.add(
        IdempotencyRecord(
            organization_id=org_ctx.organization_id,
            operation_scope="HANDOVER_CREATE",
            idempotency_key=payload.idempotency_key,
            request_hash=req_hash,
            response_status=201,
            response_body={"handover_id": str(handover.id)},
        )
    )
    db.add(
        AuditLog(
            organization_id=org_ctx.organization_id,
            actor_user_id=org_ctx.user.id,
            action="HANDOVER_INITIATED",
            entity_type="HANDOVER",
            entity_id=handover.id,
            after_state={"status": handover.status.value, "risk_level": handover.risk_level.value},
        )
    )
    db.commit()
    db.refresh(handover)
    return _to_handover_out(handover)


def _verify_side_authority(
    db: Session,
    org_ctx: OrgContext,
    holder_type: HolderType,
    holder_user_id: uuid.UUID | None,
    holder_station_id: uuid.UUID | None,
    accountable_org_id: uuid.UUID,
    side_label: str,
) -> None:
    if org_ctx.organization_id != accountable_org_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Not authorised for {side_label} organisation",
        )
    role = org_ctx.membership.role
    if holder_type == HolderType.PERSON:
        if org_ctx.user.id != holder_user_id and role not in {
            UserRole.ORG_ADMIN,
            UserRole.PLATFORM_ADMIN,
        }:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Only the {side_label} holder or an org admin can acknowledge",
            )
    elif holder_type == HolderType.STATION:
        if role in {UserRole.ORG_ADMIN, UserRole.PLATFORM_ADMIN, UserRole.STATION_MANAGER}:
            return
        if role == UserRole.STATION_OPERATOR:
            assigned = db.scalar(
                select(StationAssignment).where(
                    StationAssignment.organization_id == accountable_org_id,
                    StationAssignment.station_id == holder_station_id,
                    StationAssignment.user_id == org_ctx.user.id,
                    StationAssignment.is_active.is_(True),
                )
            )
            if assigned is not None:
                return
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"User is not assigned or authorised for {side_label} station",
        )


def acknowledge_handover(
    db: Session,
    org_ctx: OrgContext,
    handover_id: uuid.UUID,
    notes: str | None = None,
) -> HandoverOut:
    h = _load_handover_for_participant(db, handover_id, org_ctx)
    if h.status not in {HandoverStatus.PENDING, HandoverStatus.AWAITING_VERIFICATION}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot acknowledge handover in {h.status.value} status",
        )

    from_custody = db.scalar(select(CustodyRecord).where(CustodyRecord.id == h.from_custody_id))
    if from_custody is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Source custody missing")

    # Determine role_at_ack from authenticated org context
    if org_ctx.organization_id == from_custody.accountable_org_id and (
        h.proposed_accountable_org_id != from_custody.accountable_org_id
    ):
        role_at_ack = "SENDER"
    elif org_ctx.organization_id == h.proposed_accountable_org_id and (
        h.proposed_accountable_org_id != from_custody.accountable_org_id
    ):
        role_at_ack = "RECEIVER"
    else:
        # Same-org handover: determine by holder_user_id or station/operator
        if from_custody.holder_type == HolderType.PERSON and from_custody.holder_user_id == org_ctx.user.id:
            role_at_ack = "SENDER"
        elif (
            h.proposed_holder_type == HolderType.PERSON
            and h.proposed_holder_user_id == org_ctx.user.id
        ):
            role_at_ack = "RECEIVER"
        else:
            # Station operator / manager acting for station side
            existing_sender = db.scalar(
                select(HandoverAcknowledgment).where(
                    HandoverAcknowledgment.handover_id == h.id,
                    HandoverAcknowledgment.role_at_ack == "SENDER",
                )
            )
            role_at_ack = "RECEIVER" if existing_sender is not None else "SENDER"

    if role_at_ack == "SENDER":
        _verify_side_authority(
            db,
            org_ctx,
            from_custody.holder_type,
            from_custody.holder_user_id,
            from_custody.holder_station_id,
            from_custody.accountable_org_id,
            "SENDER",
        )
    else:
        _verify_side_authority(
            db,
            org_ctx,
            h.proposed_holder_type,
            h.proposed_holder_user_id,
            h.proposed_holder_station_id,
            h.proposed_accountable_org_id,
            "RECEIVER",
        )

    existing = db.scalar(
        select(HandoverAcknowledgment).where(
            HandoverAcknowledgment.handover_id == h.id,
            HandoverAcknowledgment.user_id == org_ctx.user.id,
        )
    )
    if existing is not None:
        return _to_handover_out(h)

    ack = HandoverAcknowledgment(
        handover_id=h.id,
        user_id=org_ctx.user.id,
        role_at_ack=role_at_ack,
        decision="ACKNOWLEDGED",
        notes=notes,
    )
    db.add(ack)
    db.commit()
    db.refresh(h)
    return _to_handover_out(h)


def refuse_handover(db: Session, org_ctx: OrgContext, handover_id: uuid.UUID) -> HandoverOut:
    h = _load_handover_for_participant(db, handover_id, org_ctx)
    if h.status not in {HandoverStatus.PENDING, HandoverStatus.AWAITING_VERIFICATION}:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Handover cannot be refused")
    h.status = HandoverStatus.REFUSED
    db.commit()
    db.refresh(h)
    return _to_handover_out(h)


def cancel_handover(db: Session, org_ctx: OrgContext, handover_id: uuid.UUID) -> HandoverOut:
    h = _load_handover_for_participant(db, handover_id, org_ctx)
    if h.initiator_user_id != org_ctx.user.id and "org:manage" not in org_ctx.permissions:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only initiator or admin can cancel")
    if h.status not in {HandoverStatus.PENDING, HandoverStatus.AWAITING_VERIFICATION}:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Handover cannot be cancelled")
    h.status = HandoverStatus.CANCELLED
    db.commit()
    db.refresh(h)
    return _to_handover_out(h)


def add_verification_signal(
    db: Session,
    org_ctx: OrgContext,
    handover_id: uuid.UUID,
    payload: VerificationSignalRequest,
) -> dict:
    h = _load_handover_for_participant(db, handover_id, org_ctx)
    sig = VerificationSignal(
        handover_id=h.id,
        signal_type=payload.signal_type,
        result=payload.result,
        source=payload.source,
        recorded_by=org_ctx.user.id,
        evidence_id=payload.evidence_id,
        details=payload.details,
    )
    db.add(sig)
    db.commit()
    db.refresh(sig)
    return {"id": str(sig.id), "signal_type": sig.signal_type.value, "result": sig.result.value}


def add_condition_report(
    db: Session,
    org_ctx: OrgContext,
    handover_id: uuid.UUID,
    payload: ConditionReportRequest,
) -> dict:
    h = _load_handover_for_participant(db, handover_id, org_ctx)
    rep = BatteryConditionReport(
        handover_id=h.id,
        reported_by=org_ctx.user.id,
        condition_grade=payload.condition_grade,
        damage_noted=payload.damage_noted,
        notes=payload.notes,
    )
    db.add(rep)
    db.commit()
    db.refresh(rep)
    return {"id": str(rep.id), "condition_grade": rep.condition_grade, "damage_noted": rep.damage_noted}


def accept_handover(db: Session, org_ctx: OrgContext, handover_id: uuid.UUID) -> HandoverOut:
    """Atomic handover acceptance with risk re-evaluation and custody transition."""
    try:
        h = db.scalar(select(Handover).where(Handover.id == handover_id).with_for_update())
        if h is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Handover not found")

        bat = db.scalar(select(Battery).where(Battery.id == h.battery_id).with_for_update())
        if bat is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Battery not found")

        from_custody = db.scalar(
            select(CustodyRecord).where(CustodyRecord.id == h.from_custody_id).with_for_update()
        )
        if from_custody is None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Source custody not found")

        if org_ctx.organization_id not in {
            h.organization_id,
            h.proposed_accountable_org_id,
            from_custody.accountable_org_id,
        }:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Handover not found")

        if h.status not in {HandoverStatus.PENDING, HandoverStatus.AWAITING_VERIFICATION}:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Handover is in {h.status.value} status",
            )

        now = datetime.now(timezone.utc)
        if h.expires_at <= now:
            h.status = HandoverStatus.EXPIRED
            db.commit()
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Handover has expired")

        if bat.current_custody_id != h.from_custody_id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Stale source custody: battery custody has changed",
            )

        acks = db.scalars(
            select(HandoverAcknowledgment).where(HandoverAcknowledgment.handover_id == h.id)
        ).all()
        ack_roles = {a.role_at_ack for a in acks if a.decision == "ACKNOWLEDGED"}
        ack_users = {a.user_id for a in acks if a.decision == "ACKNOWLEDGED"}
        if "SENDER" not in ack_roles or "RECEIVER" not in ack_roles or len(ack_users) < 2:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Both SENDER and RECEIVER acknowledgements by distinct users are required",
            )

        reports = db.scalars(
            select(BatteryConditionReport).where(BatteryConditionReport.handover_id == h.id)
        ).all()
        signals = db.scalars(
            select(VerificationSignal).where(VerificationSignal.handover_id == h.id)
        ).all()

        # Recalculate risk at acceptance time
        risk = evaluate_handover_risk(
            battery=bat,
            from_custody=from_custody,
            proposed_holder_type=h.proposed_holder_type,
            proposed_accountable_org_id=h.proposed_accountable_org_id,
            condition_reports=list(reports),
        )
        h.risk_score = risk.score
        h.risk_level = risk.level
        db.add(
            AuditLog(
                organization_id=org_ctx.organization_id,
                actor_user_id=org_ctx.user.id,
                action="HANDOVER_RISK_EVALUATED",
                entity_type="HANDOVER",
                entity_id=h.id,
                after_state={
                    "policy_version": risk.policy_version,
                    "risk_score": risk.score,
                    "risk_level": risk.level.value,
                    "reasons": risk.reasons,
                    "evaluated_at": now.isoformat(),
                },
            )
        )

        if risk.level == RiskLevel.CRITICAL:
            h.status = HandoverStatus.BLOCKED
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Handover blocked due to CRITICAL risk",
            )

        passed_signals = {s.signal_type for s in signals if s.result == SignalResult.PASS}
        if risk.level == RiskLevel.MEDIUM:
            if not ({SignalType.OTP_CONFIRMATION, SignalType.STATION_KIOSK_CHECK} & passed_signals):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="MEDIUM risk requires OTP_CONFIRMATION or STATION_KIOSK_CHECK signal",
                )

        if risk.level == RiskLevel.HIGH:
            if SignalType.PHOTO_EVIDENCE not in passed_signals:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="HIGH risk requires PHOTO_EVIDENCE signal",
                )
            if "handover:approve_high_risk" not in org_ctx.permissions:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="HIGH risk requires human approval (handover:approve_high_risk)",
                )

        # Execute internal custody transition in the same transaction
        custody_service.transition_custody(
            db=db,
            organization_id=bat.organization_id,
            actor_user_id=org_ctx.user.id,
            battery_id=bat.id,
            payload=CustodyTransitionRequest(
                holder_type=h.proposed_holder_type,
                holder_user_id=h.proposed_holder_user_id,
                holder_station_id=h.proposed_holder_station_id,
                accountable_org_id=h.proposed_accountable_org_id,
                fleet_id=h.proposed_fleet_id,
                vehicle_id=h.proposed_vehicle_id,
                event_type="HANDOVER_ACCEPTED",
            ),
            handover_id=h.id,
            commit=False,
        )

        h.status = HandoverStatus.ACCEPTED
        db.commit()
        db.refresh(h)
        return _to_handover_out(h)
    except HTTPException:
        raise
    except Exception:
        db.rollback()
        raise
