import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import BatteryLifecycleStatus, CustodyStatus, HolderType
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin, utc_now


class Battery(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "batteries"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_batteries_org_id"),
        UniqueConstraint("organization_id", "serial_number", name="uq_batteries_org_serial"),
        UniqueConstraint("organization_id", "qr_code", name="uq_batteries_org_qr"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    serial_number: Mapped[str] = mapped_column(String(128), nullable=False)
    qr_code: Mapped[str] = mapped_column(String(255), nullable=False)
    battery_type: Mapped[str] = mapped_column(String(64), nullable=False)
    lifecycle_status: Mapped[BatteryLifecycleStatus] = mapped_column(
        Enum(BatteryLifecycleStatus, name="battery_lifecycle_status"),
        nullable=False,
        default=BatteryLifecycleStatus.ACTIVE,
    )
    current_custody_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("custody_records.id", ondelete="SET NULL", use_alter=True, name="fk_batteries_current_custody"),
        nullable=True,
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    custody_records: Mapped[list["CustodyRecord"]] = relationship(
        back_populates="battery",
        foreign_keys="CustodyRecord.battery_id",
    )


class CustodyRecord(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "custody_records"
    __table_args__ = (
        CheckConstraint(
            "(holder_type = 'PERSON' AND holder_user_id IS NOT NULL AND holder_station_id IS NULL) OR "
            "(holder_type = 'STATION' AND holder_station_id IS NOT NULL AND holder_user_id IS NULL)",
            name="ck_custody_holder_exclusivity",
        ),
        Index(
            "uq_custody_active_per_battery",
            "battery_id",
            unique=True,
            postgresql_where=text("status = 'ACTIVE'"),
        ),
        ForeignKeyConstraint(
            ["accountable_org_id", "holder_station_id"],
            ["stations.organization_id", "stations.id"],
            name="fk_custody_org_station",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["accountable_org_id", "fleet_id"],
            ["fleets.organization_id", "fleets.id"],
            name="fk_custody_org_fleet",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["accountable_org_id", "vehicle_id"],
            ["vehicles.organization_id", "vehicles.id"],
            name="fk_custody_org_vehicle",
            ondelete="RESTRICT",
        ),
    )

    battery_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("batteries.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    holder_type: Mapped[HolderType] = mapped_column(
        Enum(HolderType, name="holder_type"),
        nullable=False,
    )
    holder_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    holder_station_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        index=True,
    )
    accountable_org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    fleet_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    vehicle_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    status: Mapped[CustodyStatus] = mapped_column(
        Enum(CustodyStatus, name="custody_status"),
        nullable=False,
        default=CustodyStatus.ACTIVE,
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=func.now(),
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    battery: Mapped["Battery"] = relationship(
        back_populates="custody_records",
        foreign_keys=[battery_id],
    )


class CustodyEvent(Base, UUIDPrimaryKeyMixin):
    """Append-only custody transition log."""

    __tablename__ = "custody_events"

    battery_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("batteries.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    from_custody_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("custody_records.id", ondelete="RESTRICT"),
        nullable=True,
    )
    to_custody_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("custody_records.id", ondelete="RESTRICT"),
        nullable=False,
    )
    handover_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("handovers.id", ondelete="RESTRICT", use_alter=True, name="fk_custody_events_handover"),
        nullable=True,
    )
    actor_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    metadata_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=func.now(),
    )
