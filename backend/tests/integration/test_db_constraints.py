import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import (
    Battery,
    CustodyGap,
    CustodyRecord,
    EvidenceFile,
    EvidenceReference,
    Fleet,
    IdempotencyRecord,
    Organization,
    Station,
    User,
    Vehicle,
)
from app.models.enums import GapStatus, GapType, HolderType, IncidentSeverity


def _pg_available() -> bool:
    try:
        engine = create_engine(settings.database_url, pool_pre_ping=True)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(
    not _pg_available(),
    reason="PostgreSQL is not reachable on DATABASE_URL; start Docker/PostgreSQL to run integration tests.",
)


@pytest.fixture
def db_session():
    engine = create_engine(settings.database_url, pool_pre_ping=True)
    with Session(engine) as session:
        yield session
        session.rollback()


def test_1_duplicate_active_custody_rejected(db_session: Session):
    org = Organization(name="Org A", slug=f"org-a-{uuid.uuid4().hex[:6]}")
    user = User(email=f"u1-{uuid.uuid4().hex[:6]}@example.com", full_name="U1", password_hash="x")
    db_session.add_all([org, user])
    db_session.flush()

    bat = Battery(
        organization_id=org.id,
        serial_number=f"SN-{uuid.uuid4().hex[:6]}",
        qr_code=f"QR-{uuid.uuid4().hex[:6]}",
        battery_type="LFP_48V",
    )
    db_session.add(bat)
    db_session.flush()

    c1 = CustodyRecord(
        battery_id=bat.id,
        holder_type=HolderType.PERSON,
        holder_user_id=user.id,
        accountable_org_id=org.id,
    )
    db_session.add(c1)
    db_session.flush()

    c2 = CustodyRecord(
        battery_id=bat.id,
        holder_type=HolderType.PERSON,
        holder_user_id=user.id,
        accountable_org_id=org.id,
    )
    db_session.add(c2)
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_2_person_holder_with_station_id_rejected(db_session: Session):
    org = Organization(name="Org B", slug=f"org-b-{uuid.uuid4().hex[:6]}")
    user = User(email=f"u2-{uuid.uuid4().hex[:6]}@example.com", full_name="U2", password_hash="x")
    db_session.add_all([org, user])
    db_session.flush()

    station = Station(organization_id=org.id, code=f"ST-{uuid.uuid4().hex[:4]}", name="S1")
    bat = Battery(
        organization_id=org.id,
        serial_number=f"SN-{uuid.uuid4().hex[:6]}",
        qr_code=f"QR-{uuid.uuid4().hex[:6]}",
        battery_type="LFP_48V",
    )
    db_session.add_all([station, bat])
    db_session.flush()

    c = CustodyRecord(
        battery_id=bat.id,
        holder_type=HolderType.PERSON,
        holder_user_id=user.id,
        holder_station_id=station.id,
        accountable_org_id=org.id,
    )
    db_session.add(c)
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_3_station_holder_with_user_id_rejected(db_session: Session):
    org = Organization(name="Org C", slug=f"org-c-{uuid.uuid4().hex[:6]}")
    user = User(email=f"u3-{uuid.uuid4().hex[:6]}@example.com", full_name="U3", password_hash="x")
    db_session.add_all([org, user])
    db_session.flush()

    station = Station(organization_id=org.id, code=f"ST-{uuid.uuid4().hex[:4]}", name="S1")
    bat = Battery(
        organization_id=org.id,
        serial_number=f"SN-{uuid.uuid4().hex[:6]}",
        qr_code=f"QR-{uuid.uuid4().hex[:6]}",
        battery_type="LFP_48V",
    )
    db_session.add_all([station, bat])
    db_session.flush()

    c = CustodyRecord(
        battery_id=bat.id,
        holder_type=HolderType.STATION,
        holder_user_id=user.id,
        holder_station_id=station.id,
        accountable_org_id=org.id,
    )
    db_session.add(c)
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_4_invalid_tenant_station_relationship_rejected(db_session: Session):
    org1 = Organization(name="Org 1", slug=f"org1-{uuid.uuid4().hex[:6]}")
    org2 = Organization(name="Org 2", slug=f"org2-{uuid.uuid4().hex[:6]}")
    db_session.add_all([org1, org2])
    db_session.flush()

    station_org2 = Station(organization_id=org2.id, code=f"ST-{uuid.uuid4().hex[:4]}", name="S2")
    bat_org1 = Battery(
        organization_id=org1.id,
        serial_number=f"SN-{uuid.uuid4().hex[:6]}",
        qr_code=f"QR-{uuid.uuid4().hex[:6]}",
        battery_type="LFP_48V",
    )
    db_session.add_all([station_org2, bat_org1])
    db_session.flush()

    c = CustodyRecord(
        battery_id=bat_org1.id,
        holder_type=HolderType.STATION,
        holder_station_id=station_org2.id,
        accountable_org_id=org1.id,
    )
    db_session.add(c)
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_5_invalid_fleet_vehicle_relationship_rejected(db_session: Session):
    org1 = Organization(name="Org F1", slug=f"orgf1-{uuid.uuid4().hex[:6]}")
    org2 = Organization(name="Org F2", slug=f"orgf2-{uuid.uuid4().hex[:6]}")
    db_session.add_all([org1, org2])
    db_session.flush()

    fleet_org2 = Fleet(organization_id=org2.id, name=f"Fleet-{uuid.uuid4().hex[:4]}")
    db_session.add(fleet_org2)
    db_session.flush()

    v = Vehicle(
        organization_id=org1.id,
        fleet_id=fleet_org2.id,
        registration_number=f"KA01-{uuid.uuid4().hex[:4]}",
    )
    db_session.add(v)
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_6_duplicate_battery_serial_same_org_rejected(db_session: Session):
    org = Organization(name="Org S", slug=f"orgs-{uuid.uuid4().hex[:6]}")
    db_session.add(org)
    db_session.flush()

    serial = f"SN-DUP-{uuid.uuid4().hex[:6]}"
    b1 = Battery(organization_id=org.id, serial_number=serial, qr_code="QR-1", battery_type="LFP_48V")
    b2 = Battery(organization_id=org.id, serial_number=serial, qr_code="QR-2", battery_type="LFP_48V")
    db_session.add_all([b1, b2])
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_6b_duplicate_battery_qr_same_org_rejected(db_session: Session):
    org = Organization(name="Org Q", slug=f"orgq-{uuid.uuid4().hex[:6]}")
    db_session.add(org)
    db_session.flush()

    qr = f"QR-DUP-{uuid.uuid4().hex[:6]}"
    b1 = Battery(organization_id=org.id, serial_number="SN-1", qr_code=qr, battery_type="LFP_48V")
    b2 = Battery(organization_id=org.id, serial_number="SN-2", qr_code=qr, battery_type="LFP_48V")
    db_session.add_all([b1, b2])
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_7_duplicate_active_custody_gap_rejected(db_session: Session):
    org = Organization(name="Org G1", slug=f"orgg1-{uuid.uuid4().hex[:6]}")
    db_session.add(org)
    db_session.flush()

    bat = Battery(
        organization_id=org.id,
        serial_number=f"SN-{uuid.uuid4().hex[:6]}",
        qr_code=f"QR-{uuid.uuid4().hex[:6]}",
        battery_type="LFP_48V",
    )
    db_session.add(bat)
    db_session.flush()

    g1 = CustodyGap(
        organization_id=org.id,
        battery_id=bat.id,
        gap_type=GapType.RECONCILIATION_GAP,
        severity=IncidentSeverity.HIGH,
        status=GapStatus.OPEN,
        detection_reason="Mismatch 1",
        source_references={},
    )
    g2 = CustodyGap(
        organization_id=org.id,
        battery_id=bat.id,
        gap_type=GapType.RECONCILIATION_GAP,
        severity=IncidentSeverity.HIGH,
        status=GapStatus.OPEN,
        detection_reason="Mismatch 2",
        source_references={},
    )
    db_session.add_all([g1, g2])
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_8_resolved_gap_allows_later_legitimate_gap(db_session: Session):
    org = Organization(name="Org G2", slug=f"orgg2-{uuid.uuid4().hex[:6]}")
    db_session.add(org)
    db_session.flush()

    bat = Battery(
        organization_id=org.id,
        serial_number=f"SN-{uuid.uuid4().hex[:6]}",
        qr_code=f"QR-{uuid.uuid4().hex[:6]}",
        battery_type="LFP_48V",
    )
    db_session.add(bat)
    db_session.flush()

    g1 = CustodyGap(
        organization_id=org.id,
        battery_id=bat.id,
        gap_type=GapType.RECONCILIATION_GAP,
        severity=IncidentSeverity.HIGH,
        status=GapStatus.RESOLVED,
        detection_reason="Resolved mismatch",
        source_references={},
        resolved_at=datetime.now(timezone.utc),
    )
    g2 = CustodyGap(
        organization_id=org.id,
        battery_id=bat.id,
        gap_type=GapType.RECONCILIATION_GAP,
        severity=IncidentSeverity.HIGH,
        status=GapStatus.OPEN,
        detection_reason="New mismatch",
        source_references={},
    )
    db_session.add_all([g1, g2])
    db_session.flush()


def test_9_duplicate_idempotency_key_same_scope_rejected(db_session: Session):
    org = Organization(name="Org I", slug=f"orgi-{uuid.uuid4().hex[:6]}")
    db_session.add(org)
    db_session.flush()

    key = f"idem-{uuid.uuid4().hex[:6]}"
    r1 = IdempotencyRecord(
        organization_id=org.id,
        operation_scope="HANDOVER_CREATE",
        idempotency_key=key,
        request_hash="abc123",
    )
    r2 = IdempotencyRecord(
        organization_id=org.id,
        operation_scope="HANDOVER_CREATE",
        idempotency_key=key,
        request_hash="def456",
    )
    db_session.add_all([r1, r2])
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_10_cross_tenant_evidence_reference_rejected(db_session: Session):
    org1 = Organization(name="Org E1", slug=f"orge1-{uuid.uuid4().hex[:6]}")
    org2 = Organization(name="Org E2", slug=f"orge2-{uuid.uuid4().hex[:6]}")
    user = User(email=f"ue-{uuid.uuid4().hex[:6]}@example.com", full_name="UE", password_hash="x")
    db_session.add_all([org1, org2, user])
    db_session.flush()

    ef = EvidenceFile(
        organization_id=org1.id,
        uploaded_by=user.id,
        storage_key=f"key-{uuid.uuid4().hex[:6]}",
        file_name="photo.jpg",
        content_type="image/jpeg",
        size_bytes=1234,
        checksum_sha256="0" * 64,
    )
    db_session.add(ef)
    db_session.flush()

    ref = EvidenceReference(
        organization_id=org2.id,
        evidence_file_id=ef.id,
        entity_type="INCIDENT",
        entity_id=uuid.uuid4(),
    )
    db_session.add(ref)
    with pytest.raises(IntegrityError):
        db_session.flush()
