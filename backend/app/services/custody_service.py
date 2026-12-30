import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.custody import Battery, CustodyEvent, CustodyRecord
from app.models.enums import BatteryLifecycleStatus, CustodyStatus, HolderType
from app.models.identity import Fleet, OrganizationMembership, Station, Vehicle
from app.models.reliability import AuditLog, OutboxEvent
from app.schemas.battery import BatteryOut, CustodyTransitionRequest
from app.services.battery_service import to_battery_out


def transition_custody(
    db: Session,
    organization_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    battery_id: uuid.UUID,
    payload: CustodyTransitionRequest,
    handover_id: uuid.UUID | None = None,
    commit: bool = True,
) -> BatteryOut:
    """Execute an atomic 11-step custody transition in a single database transaction."""
    try:
        # 1. Lock the battery row using SELECT FOR UPDATE
        bat = db.scalar(
            select(Battery)
            .where(Battery.id == battery_id, Battery.organization_id == organization_id)
            .with_for_update()
        )
        if bat is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Battery not found")

        if payload.expected_version is not None and bat.version != payload.expected_version:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Version conflict: expected {payload.expected_version}, actual {bat.version}",
            )

        # 2. Load and authorise current custody
        prev_custody: CustodyRecord | None = None
        if bat.current_custody_id is not None:
            prev_custody = db.scalar(
                select(CustodyRecord)
                .where(CustodyRecord.id == bat.current_custody_id)
                .with_for_update()
            )
            if prev_custody is None or prev_custody.status != CustodyStatus.ACTIVE:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Current custody pointer is inconsistent",
                )

        # 3. Validate battery lifecycle status
        if bat.lifecycle_status != BatteryLifecycleStatus.ACTIVE:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot transfer battery in {bat.lifecycle_status.value} status",
            )

        # 4. Verify no conflicting active custody exists
        active_custodies = db.scalars(
            select(CustodyRecord).where(
                CustodyRecord.battery_id == bat.id,
                CustodyRecord.status == CustodyStatus.ACTIVE,
            )
        ).all()
        if len(active_custodies) > 1:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Multiple active custody records detected",
            )
        if len(active_custodies) == 1 and (
            prev_custody is None or active_custodies[0].id != prev_custody.id
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Conflicting active custody record exists",
            )

        # Validate destination holder & organisation consistency
        target_org_id = payload.accountable_org_id or organization_id
        if payload.holder_type == HolderType.PERSON:
            if payload.holder_user_id is None or payload.holder_station_id is not None:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="PERSON holder requires holder_user_id and no holder_station_id",
                )
            mem = db.scalar(
                select(OrganizationMembership).where(
                    OrganizationMembership.organization_id == target_org_id,
                    OrganizationMembership.user_id == payload.holder_user_id,
                    OrganizationMembership.is_active.is_(True),
                )
            )
            if mem is None:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Target holder user is not an active member of accountable organisation",
                )
        elif payload.holder_type == HolderType.STATION:
            if payload.holder_station_id is None or payload.holder_user_id is not None:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="STATION holder requires holder_station_id and no holder_user_id",
                )
            station = db.scalar(
                select(Station).where(
                    Station.id == payload.holder_station_id,
                    Station.organization_id == target_org_id,
                    Station.is_active.is_(True),
                )
            )
            if station is None:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Target station does not belong to accountable organisation or is inactive",
                )

        if payload.fleet_id is not None:
            fleet = db.scalar(
                select(Fleet).where(
                    Fleet.id == payload.fleet_id,
                    Fleet.organization_id == target_org_id,
                )
            )
            if fleet is None:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Fleet does not belong to accountable organisation",
                )

        if payload.vehicle_id is not None:
            vehicle = db.scalar(
                select(Vehicle).where(
                    Vehicle.id == payload.vehicle_id,
                    Vehicle.organization_id == target_org_id,
                )
            )
            if vehicle is None:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Vehicle does not belong to accountable organisation",
                )
            if payload.fleet_id is not None and vehicle.fleet_id != payload.fleet_id:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Vehicle does not belong to specified fleet",
                )

        now = datetime.now(timezone.utc)

        # 5. Close previous custody
        if prev_custody is not None:
            prev_custody.status = CustodyStatus.ENDED
            prev_custody.ended_at = now
            db.flush()

        # 6. Create new custody
        new_custody = CustodyRecord(
            battery_id=bat.id,
            holder_type=payload.holder_type,
            holder_user_id=payload.holder_user_id,
            holder_station_id=payload.holder_station_id,
            accountable_org_id=target_org_id,
            fleet_id=payload.fleet_id,
            vehicle_id=payload.vehicle_id,
            status=CustodyStatus.ACTIVE,
            started_at=now,
        )
        db.add(new_custody)
        db.flush()

        # 7. Append custody event
        event = CustodyEvent(
            battery_id=bat.id,
            from_custody_id=prev_custody.id if prev_custody else None,
            to_custody_id=new_custody.id,
            handover_id=handover_id,
            actor_user_id=actor_user_id,
            event_type=payload.event_type,
            metadata_json={
                "holder_type": payload.holder_type.value,
                "accountable_org_id": str(target_org_id),
            },
        )
        db.add(event)

        # 8. Update battery.current_custody_id & 9. Increment battery.version
        bat.current_custody_id = new_custody.id
        bat.version += 1

        # 10. Write audit and outbox records
        db.add(
            AuditLog(
                organization_id=organization_id,
                actor_user_id=actor_user_id,
                action="CUSTODY_TRANSITIONED",
                entity_type="BATTERY",
                entity_id=bat.id,
                before_state={"custody_id": str(prev_custody.id) if prev_custody else None},
                after_state={"custody_id": str(new_custody.id), "version": bat.version},
            )
        )
        db.add(
            OutboxEvent(
                organization_id=organization_id,
                event_type="battery.custody.transitioned",
                payload_json={
                    "battery_id": str(bat.id),
                    "from_custody_id": str(prev_custody.id) if prev_custody else None,
                    "to_custody_id": str(new_custody.id),
                },
            )
        )

        # 11. Commit (if standalone)
        if commit:
            db.commit()
            db.refresh(bat)
            db.refresh(new_custody)
        else:
            db.flush()
        return to_battery_out(bat, new_custody)
    except Exception:
        db.rollback()
        raise
