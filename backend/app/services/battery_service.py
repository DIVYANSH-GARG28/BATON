import uuid

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.custody import Battery, CustodyEvent, CustodyRecord
from app.models.enums import BatteryLifecycleStatus
from app.models.reliability import AuditLog
from app.schemas.battery import (
    BatteryCreateRequest,
    BatteryOut,
    CustodyEventOut,
    CustodyRecordOut,
)

ALLOWED_LIFECYCLE_TRANSITIONS: dict[BatteryLifecycleStatus, set[BatteryLifecycleStatus]] = {
    BatteryLifecycleStatus.ACTIVE: {
        BatteryLifecycleStatus.MAINTENANCE,
        BatteryLifecycleStatus.QUARANTINED,
        BatteryLifecycleStatus.RETIRED,
        BatteryLifecycleStatus.LOST,
    },
    BatteryLifecycleStatus.MAINTENANCE: {
        BatteryLifecycleStatus.ACTIVE,
        BatteryLifecycleStatus.QUARANTINED,
        BatteryLifecycleStatus.RETIRED,
        BatteryLifecycleStatus.LOST,
    },
    BatteryLifecycleStatus.QUARANTINED: {
        BatteryLifecycleStatus.ACTIVE,
        BatteryLifecycleStatus.MAINTENANCE,
        BatteryLifecycleStatus.RETIRED,
        BatteryLifecycleStatus.LOST,
    },
    BatteryLifecycleStatus.LOST: {
        BatteryLifecycleStatus.ACTIVE,
        BatteryLifecycleStatus.QUARANTINED,
        BatteryLifecycleStatus.RETIRED,
    },
    BatteryLifecycleStatus.RETIRED: set(),
}


def _to_custody_out(rec: CustodyRecord | None) -> CustodyRecordOut | None:
    if rec is None:
        return None
    return CustodyRecordOut(
        id=rec.id,
        battery_id=rec.battery_id,
        holder_type=rec.holder_type,
        holder_user_id=rec.holder_user_id,
        holder_station_id=rec.holder_station_id,
        accountable_org_id=rec.accountable_org_id,
        fleet_id=rec.fleet_id,
        vehicle_id=rec.vehicle_id,
        status=rec.status,
        started_at=rec.started_at,
        ended_at=rec.ended_at,
    )


def to_battery_out(bat: Battery, custody: CustodyRecord | None = None) -> BatteryOut:
    return BatteryOut(
        id=bat.id,
        organization_id=bat.organization_id,
        serial_number=bat.serial_number,
        qr_code=bat.qr_code,
        battery_type=bat.battery_type,
        lifecycle_status=bat.lifecycle_status,
        current_custody_id=bat.current_custody_id,
        version=bat.version,
        current_custody=_to_custody_out(custody),
    )


def register_battery(
    db: Session,
    organization_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    payload: BatteryCreateRequest,
) -> BatteryOut:
    if payload.organization_id is not None and payload.organization_id != organization_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot register battery for another organisation",
        )

    bat = Battery(
        organization_id=organization_id,
        serial_number=payload.serial_number.strip(),
        qr_code=payload.qr_code.strip(),
        battery_type=payload.battery_type.strip(),
    )
    db.add(bat)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Battery with this serial number or QR code already exists in organisation",
        )

    # Auto-commission to first active station if available so battery is immediately handover-ready
    from app.models.enums import CustodyStatus, HolderType
    from app.models.identity import Station

    first_station = db.scalar(
        select(Station).where(Station.organization_id == organization_id, Station.is_active.is_(True))
    )
    if first_station is not None:
        cust = CustodyRecord(
            battery_id=bat.id,
            holder_type=HolderType.STATION,
            holder_station_id=first_station.id,
            accountable_org_id=organization_id,
            status=CustodyStatus.ACTIVE,
        )
        db.add(cust)
        db.flush()
        bat.current_custody_id = cust.id
        db.add(
            CustodyEvent(
                battery_id=bat.id,
                from_custody_id=None,
                to_custody_id=cust.id,
                actor_user_id=actor_user_id,
                event_type="INITIAL_COMMISSIONING",
                metadata_json={"station_id": str(first_station.id)},
            )
        )

    db.add(
        AuditLog(
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            action="BATTERY_REGISTERED",
            entity_type="BATTERY",
            entity_id=bat.id,
            before_state=None,
            after_state={"serial_number": bat.serial_number, "qr_code": bat.qr_code},
        )
    )
    db.commit()
    db.refresh(bat)
    return to_battery_out(bat)


def list_batteries(
    db: Session,
    organization_id: uuid.UUID,
    lifecycle_status: BatteryLifecycleStatus | None = None,
    search: str | None = None,
) -> list[BatteryOut]:
    stmt = select(Battery).where(Battery.organization_id == organization_id)
    if lifecycle_status is not None:
        stmt = stmt.where(Battery.lifecycle_status == lifecycle_status)
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(or_(Battery.serial_number.ilike(term), Battery.qr_code.ilike(term)))
    rows = db.scalars(stmt.order_by(Battery.created_at.desc())).all()
    return [to_battery_out(b) for b in rows]


def get_battery_detail(
    db: Session,
    organization_id: uuid.UUID,
    battery_id: uuid.UUID | None = None,
    qr_code: str | None = None,
) -> BatteryOut:
    stmt = select(Battery).where(Battery.organization_id == organization_id)
    if battery_id is not None:
        stmt = stmt.where(Battery.id == battery_id)
    elif qr_code is not None:
        stmt = stmt.where(Battery.qr_code == qr_code)
    else:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Battery identifier required")

    bat = db.scalar(stmt)
    if bat is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Battery not found")

    custody = None
    if bat.current_custody_id is not None:
        custody = db.scalar(select(CustodyRecord).where(CustodyRecord.id == bat.current_custody_id))
    return to_battery_out(bat, custody)


def update_battery_lifecycle(
    db: Session,
    organization_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    battery_id: uuid.UUID,
    new_status: BatteryLifecycleStatus,
) -> BatteryOut:
    bat = db.scalar(
        select(Battery)
        .where(Battery.id == battery_id, Battery.organization_id == organization_id)
        .with_for_update()
    )
    if bat is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Battery not found")

    if new_status == bat.lifecycle_status:
        return to_battery_out(bat)

    allowed = ALLOWED_LIFECYCLE_TRANSITIONS.get(bat.lifecycle_status, set())
    if new_status not in allowed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Invalid lifecycle transition from {bat.lifecycle_status.value} to {new_status.value}",
        )

    old_status = bat.lifecycle_status
    bat.lifecycle_status = new_status
    bat.version += 1

    db.add(
        AuditLog(
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            action="BATTERY_LIFECYCLE_UPDATED",
            entity_type="BATTERY",
            entity_id=bat.id,
            before_state={"lifecycle_status": old_status.value},
            after_state={"lifecycle_status": new_status.value},
        )
    )
    db.commit()
    db.refresh(bat)
    return to_battery_out(bat)


def get_custody_history(
    db: Session,
    organization_id: uuid.UUID,
    battery_id: uuid.UUID,
) -> dict:
    bat = db.scalar(
        select(Battery).where(Battery.id == battery_id, Battery.organization_id == organization_id)
    )
    if bat is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Battery not found")

    records = db.scalars(
        select(CustodyRecord)
        .where(CustodyRecord.battery_id == battery_id)
        .order_by(CustodyRecord.started_at.desc())
    ).all()
    events = db.scalars(
        select(CustodyEvent)
        .where(CustodyEvent.battery_id == battery_id)
        .order_by(CustodyEvent.created_at.desc())
    ).all()
    return {
        "battery_id": bat.id,
        "records": [_to_custody_out(r) for r in records],
        "events": [
            CustodyEventOut(
                id=e.id,
                battery_id=e.battery_id,
                from_custody_id=e.from_custody_id,
                to_custody_id=e.to_custody_id,
                actor_user_id=e.actor_user_id,
                event_type=e.event_type,
                created_at=e.created_at,
            )
            for e in events
        ],
    }
