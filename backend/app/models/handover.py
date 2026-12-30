import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import HandoverStatus, HolderType, RiskLevel, SignalResult, SignalType
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin, utc_now


class Handover(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "handovers"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_handovers_org_id"),
        UniqueConstraint("organization_id", "idempotency_key", name="uq_handovers_org_idempotency"),
        CheckConstraint(
            "(proposed_holder_type = 'PERSON' AND proposed_holder_user_id IS NOT NULL AND proposed_holder_station_id IS NULL) OR "
            "(proposed_holder_type = 'STATION' AND proposed_holder_station_id IS NOT NULL AND proposed_holder_user_id IS NULL)",
            name="ck_handover_proposed_holder_exclusivity",
        ),
        ForeignKeyConstraint(
            ["proposed_accountable_org_id", "proposed_holder_station_id"],
            ["stations.organization_id", "stations.id"],
            name="fk_handover_proposed_org_station",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["proposed_accountable_org_id", "proposed_fleet_id"],
            ["fleets.organization_id", "fleets.id"],
            name="fk_handover_proposed_org_fleet",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["proposed_accountable_org_id", "proposed_vehicle_id"],
            ["vehicles.organization_id", "vehicles.id"],
            name="fk_handover_proposed_org_vehicle",
            ondelete="RESTRICT",
        ),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    battery_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("batteries.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    initiator_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    from_custody_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("custody_records.id", ondelete="RESTRICT"),
        nullable=False,
    )

    # Complete proposed destination fields
    proposed_holder_type: Mapped[HolderType] = mapped_column(
        Enum(HolderType, name="holder_type"),
        nullable=False,
    )
    proposed_holder_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )
    proposed_holder_station_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )
    proposed_accountable_org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        nullable=False,
    )
    proposed_fleet_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    proposed_vehicle_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)

    status: Mapped[HandoverStatus] = mapped_column(
        Enum(HandoverStatus, name="handover_status"),
        nullable=False,
        default=HandoverStatus.PENDING,
    )
    risk_score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    risk_level: Mapped[RiskLevel] = mapped_column(
        Enum(RiskLevel, name="risk_level"),
        nullable=False,
        default=RiskLevel.LOW,
    )
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    acknowledgments: Mapped[list["HandoverAcknowledgment"]] = relationship(back_populates="handover")
    verification_signals: Mapped[list["VerificationSignal"]] = relationship(back_populates="handover")
    condition_reports: Mapped[list["BatteryConditionReport"]] = relationship(back_populates="handover")


class HandoverAcknowledgment(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "handover_acknowledgments"
    __table_args__ = (
        UniqueConstraint("handover_id", "user_id", name="uq_handover_ack_user"),
    )

    handover_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("handovers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    role_at_ack: Mapped[str] = mapped_column(String(32), nullable=False)
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=func.now(),
    )

    handover: Mapped["Handover"] = relationship(back_populates="acknowledgments")


class VerificationSignal(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "verification_signals"

    handover_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("handovers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    signal_type: Mapped[SignalType] = mapped_column(
        Enum(SignalType, name="signal_type"),
        nullable=False,
    )
    result: Mapped[SignalResult] = mapped_column(
        Enum(SignalResult, name="signal_result"),
        nullable=False,
    )
    source: Mapped[str] = mapped_column(String(64), nullable=False)
    recorded_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    evidence_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("evidence_files.id", ondelete="SET NULL", use_alter=True, name="fk_verif_signal_evidence"),
        nullable=True,
    )
    details: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=func.now(),
    )

    handover: Mapped["Handover"] = relationship(back_populates="verification_signals")


class BatteryConditionReport(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "battery_condition_reports"

    handover_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("handovers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    reported_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    condition_grade: Mapped[str] = mapped_column(String(32), nullable=False)
    damage_noted: Mapped[bool] = mapped_column(nullable=False, default=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=func.now(),
    )

    handover: Mapped["Handover"] = relationship(back_populates="condition_reports")
