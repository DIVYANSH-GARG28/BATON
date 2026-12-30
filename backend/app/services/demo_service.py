"""Idempotent synthetic demo dataset & safe reset service for BATON 2.0.

All demo records live in isolated demo organizations (slugs starting with 'demo-')
and are visibly labelled DEMO DATA. Resetting only affects demo-owned records
and never touches production or non-demo organization data.
"""
from datetime import datetime, timedelta, timezone
import hashlib
import uuid
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models import (
    AgentRun,
    ApprovalRequest,
    AuditLog,
    Battery,
    CustodyEvent,
    CustodyGap,
    CustodyRecord,
    EvidenceFile,
    EvidenceReference,
    Handover,
    Incident,
    InvestigationStep,
    Organization,
    OrganizationMembership,
    ReconciliationSession,
    Station,
    User,
)

DEMO_ORG_MV_ID = uuid.UUID("11111111-1111-4111-8111-111111111101")
DEMO_ORG_RR_ID = uuid.UUID("11111111-1111-4111-8111-111111111102")
DEMO_ORG_GR_ID = uuid.UUID("11111111-1111-4111-8111-111111111103")
DEMO_ORG_IDS = [DEMO_ORG_MV_ID, DEMO_ORG_RR_ID, DEMO_ORG_GR_ID]

DEMO_PASSWORD = "DemoUser@2026"

DEMO_USERS = {
    "ananya": (uuid.UUID("22222222-2222-4222-8222-222222222201"), "ananya.sharma@metrovolt.demo", "Ananya Sharma", DEMO_ORG_MV_ID, "ORG_ADMIN"),
    "rahul": (uuid.UUID("22222222-2222-4222-8222-222222222202"), "rahul.verma@metrovolt.demo", "Rahul Verma", DEMO_ORG_MV_ID, "STATION_OPERATOR"),
    "priya": (uuid.UUID("22222222-2222-4222-8222-222222222203"), "priya.singh@metrovolt.demo", "Priya Singh", DEMO_ORG_MV_ID, "INVESTIGATION_MANAGER"),
    "arjun": (uuid.UUID("22222222-2222-4222-8222-222222222204"), "arjun.mehta@rapidride.demo", "Arjun Mehta", DEMO_ORG_RR_ID, "FLEET_MANAGER"),
    "driver": (uuid.UUID("22222222-2222-4222-8222-222222222205"), "driver.demo@rapidride.demo", "Demo Driver", DEMO_ORG_RR_ID, "DRIVER"),
}

DEMO_STATIONS = {
    "cp": (uuid.UUID("33333333-3333-4333-8333-333333333301"), DEMO_ORG_MV_ID, "Connaught Place Swap Hub", "CP-HUB-01", "New Delhi"),
    "kb": (uuid.UUID("33333333-3333-4333-8333-333333333302"), DEMO_ORG_MV_ID, "Karol Bagh Battery Point", "KB-PT-02", "New Delhi"),
    "n62": (uuid.UUID("33333333-3333-4333-8333-333333333303"), DEMO_ORG_MV_ID, "Noida Sector 62 Swap Station", "N62-ST-03", "Noida"),
    "dwk": (uuid.UUID("33333333-3333-4333-8333-333333333304"), DEMO_ORG_MV_ID, "Dwarka Mobility Hub", "DWK-HUB-04", "New Delhi"),
}

DEMO_BATTERIES = {
    "1001": (uuid.UUID("44444444-4444-4444-8444-444444444401"), "BAT-MV-1001", "QR-DEMO-MV-1001"),
    "1002": (uuid.UUID("44444444-4444-4444-8444-444444444402"), "BAT-MV-1002", "QR-DEMO-MV-1002"),
    "1003": (uuid.UUID("44444444-4444-4444-8444-444444444403"), "BAT-MV-1003", "QR-DEMO-MV-1003"),
    "1004": (uuid.UUID("44444444-4444-4444-8444-444444444404"), "BAT-MV-1004", "QR-DEMO-MV-1004"),
    "1005": (uuid.UUID("44444444-4444-4444-8444-444444444405"), "BAT-MV-1005", "QR-DEMO-MV-1005"),
}

DEMO_INCIDENT_1003_ID = uuid.UUID("55555555-5555-4555-8555-555555555503")
DEMO_INCIDENT_1005_ID = uuid.UUID("55555555-5555-4555-8555-555555555505")
DEMO_GAP_1003_ID = uuid.UUID("66666666-6666-4666-8666-666666666603")
DEMO_HANDOVER_1003_ID = uuid.UUID("77777777-7777-4777-8777-777777777703")
DEMO_APPROVAL_1003_ID = uuid.UUID("88888888-8888-4888-8888-888888888803")


def seed_demo_data(db: Session) -> dict:
    """Idempotently seed the isolated BATON 2.0 demo dataset."""
    existing = db.scalar(select(Organization).where(Organization.id == DEMO_ORG_MV_ID))
    if existing is not None:
        return get_demo_summary(db)

    now = datetime.now(timezone.utc)
    pw_hash = hash_password(DEMO_PASSWORD)

    # 1. Organizations
    orgs = [
        Organization(id=DEMO_ORG_MV_ID, name="MetroVolt Energy [DEMO DATA]", slug="demo-metrovolt-energy", is_active=True),
        Organization(id=DEMO_ORG_RR_ID, name="RapidRide Mobility [DEMO DATA]", slug="demo-rapidride-mobility", is_active=True),
        Organization(id=DEMO_ORG_GR_ID, name="GreenRoute Swap Network [DEMO DATA]", slug="demo-greenroute-swap", is_active=True),
    ]
    db.add_all(orgs)
    db.flush()

    # 2. Users & Memberships
    for _key, (uid, email, full_name, org_id, role) in DEMO_USERS.items():
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            user = User(id=uid, email=email, full_name=full_name, password_hash=pw_hash, is_active=True)
            db.add(user)
            db.flush()
        db.add(
            OrganizationMembership(
                organization_id=org_id,
                user_id=user.id,
                role=role,
            )
        )
    db.flush()

    # 3. Stations
    for _key, (sid, org_id, name, code, city) in DEMO_STATIONS.items():
        db.add(
            Station(
                id=sid,
                organization_id=org_id,
                name=name,
                code=code,
                city=city,
                is_active=True,
            )
        )
    db.flush()

    # 4. Batteries + Custody Records
    cp_id = DEMO_STATIONS["cp"][0]
    kb_id = DEMO_STATIONS["kb"][0]
    n62_id = DEMO_STATIONS["n62"][0]
    dwk_id = DEMO_STATIONS["dwk"][0]
    ananya_id = DEMO_USERS["ananya"][0]
    rahul_id = DEMO_USERS["rahul"][0]
    priya_id = DEMO_USERS["priya"][0]

    custody_station_map = {
        "1001": cp_id,
        "1002": kb_id,
        "1003": cp_id,  # Authoritative custody is still Connaught Place Swap Hub!
        "1004": dwk_id,
        "1005": n62_id,
    }

    for key, (bid, serial, qr) in DEMO_BATTERIES.items():
        bat = Battery(
            id=bid,
            organization_id=DEMO_ORG_MV_ID,
            serial_number=serial,
            qr_code=qr,
            battery_type="LFP-48V-30Ah",
            lifecycle_status="ACTIVE",
            version=1 if key != "1003" else 2,
        )
        db.add(bat)
        db.flush()

        cr = CustodyRecord(
            accountable_org_id=DEMO_ORG_MV_ID,
            battery_id=bid,
            holder_type="STATION",
            holder_station_id=custody_station_map[key],
            status="ACTIVE",
            started_at=now - timedelta(hours=3),
        )
        db.add(cr)
        db.flush()
        bat.current_custody_id = cr.id

        db.add(
            CustodyEvent(
                battery_id=bid,
                to_custody_id=cr.id,
                event_type="BATTERY_REGISTERED",
                actor_user_id=ananya_id,
                created_at=now - timedelta(hours=3),
            )
        )
    db.flush()

    # 5. BAT-MV-1003 Scenario: Pending handover + Reconciliation Mismatch + Incident + Gap + Evidence + Approval
    bat_1003_id = DEMO_BATTERIES["1003"][0]
    cr_1003 = db.scalar(select(CustodyRecord).where(CustodyRecord.battery_id == bat_1003_id, CustodyRecord.status == "ACTIVE"))

    handover = Handover(
        id=DEMO_HANDOVER_1003_ID,
        organization_id=DEMO_ORG_MV_ID,
        battery_id=bat_1003_id,
        from_custody_id=cr_1003.id,
        proposed_accountable_org_id=DEMO_ORG_MV_ID,
        proposed_holder_type="STATION",
        proposed_holder_station_id=dwk_id,
        initiator_user_id=rahul_id,
        status="PENDING",
        risk_score=20,
        risk_level="LOW",
        idempotency_key="demo-handover-1003",
        expires_at=now + timedelta(hours=12),
    )
    db.add(handover)
    db.flush()

    recon = ReconciliationSession(
        organization_id=DEMO_ORG_MV_ID,
        station_id=n62_id,
        battery_id=bat_1003_id,
        conducted_by=rahul_id,
        observed_condition="GOOD",
        status="MISMATCH",
        notes="[DEMO DATA] Physical scan at Noida Sector 62 Swap Station, but authoritative custody is Connaught Place Swap Hub.",
    )
    db.add(recon)
    db.flush()

    inc_1003 = Incident(
        id=DEMO_INCIDENT_1003_ID,
        organization_id=DEMO_ORG_MV_ID,
        battery_id=bat_1003_id,
        incident_type="RECONCILIATION_MISMATCH",
        severity="HIGH",
        status="OPEN",
        detected_source="RECONCILIATION",
    )
    db.add(inc_1003)
    db.flush()

    gap_1003 = CustodyGap(
        id=DEMO_GAP_1003_ID,
        organization_id=DEMO_ORG_MV_ID,
        battery_id=bat_1003_id,
        incident_id=inc_1003.id,
        handover_id=handover.id,
        gap_type="RECONCILIATION_GAP",
        severity="HIGH",
        status="OPEN",
        detection_reason="WRONG_STATION: Observed at Noida Sector 62 Swap Station (N62-ST-03), expected at Connaught Place Swap Hub (CP-HUB-01).",
        source_references=[str(recon.id), str(cr_1003.id)],
        detected_at=now - timedelta(minutes=25),
    )
    db.add(gap_1003)
    db.flush()

    ev_bytes = b"[DEMO DATA] Station operator Rahul Verma logged physical arrival of BAT-MV-1003 at Noida Sector 62."
    ev_file = EvidenceFile(
        organization_id=DEMO_ORG_MV_ID,
        uploaded_by=rahul_id,
        file_name="noida_62_gate_log_demo.txt",
        content_type="text/plain",
        size_bytes=len(ev_bytes),
        checksum_sha256=hashlib.sha256(ev_bytes).hexdigest(),
        storage_key=f"demo/{DEMO_ORG_MV_ID}/noida_62_gate_log_demo.txt",
    )
    db.add(ev_file)
    db.flush()
    db.add(
        EvidenceReference(
            organization_id=DEMO_ORG_MV_ID,
            evidence_file_id=ev_file.id,
            entity_type="INCIDENT",
            entity_id=inc_1003.id,
        )
    )

    db.add(
        InvestigationStep(
            incident_id=inc_1003.id,
            created_by=priya_id,
            step_type="VERIFIED_FACT",
            summary="[DEMO DATA] Confirmed authoritative custody is Connaught Place Swap Hub while physical observation was logged at Noida Sector 62.",
        )
    )

    agent_run = AgentRun(
        organization_id=DEMO_ORG_MV_ID,
        incident_id=inc_1003.id,
        triggered_by=rahul_id,
        status="COMPLETED",
        findings_json={
            "verified_facts": [
                "Authoritative custody for BAT-MV-1003 is Connaught Place Swap Hub (CP-HUB-01).",
                "Physical reconciliation observation recorded BAT-MV-1003 at Noida Sector 62 Swap Station (N62-ST-03).",
            ],
            "participant_claims": [
                "Station Operator Rahul Verma logged arrival at Noida Sector 62 Swap Station."
            ],
            "available_evidence": ["noida_62_gate_log_demo.txt (SHA-256 verified)"],
            "missing_evidence": ["Signed transit manifest between Connaught Place and Noida Sector 62."],
            "inferences": ["Battery was likely routed to Noida Sector 62 without completing the Dwarka handover."],
            "recommended_next_steps": ["Verify physical serial number at Noida Sector 62 and obtain human approval before any custody adjustment."],
            "source_record_ids": [str(cr_1003.id), str(recon.id), str(inc_1003.id)],
        },
    )
    db.add(agent_run)
    db.flush()

    db.add(
        ApprovalRequest(
            id=DEMO_APPROVAL_1003_ID,
            organization_id=DEMO_ORG_MV_ID,
            agent_run_id=agent_run.id,
            incident_id=inc_1003.id,
            action_type="RECONCILE_CUSTODY_ADJUSTMENT",
            payload_json={"battery_serial": "BAT-MV-1003", "target_station_code": "N62-ST-03"},
            status="PENDING",
        )
    )

    # 6. Historical resolved incident for BAT-MV-1005
    db.add(
        Incident(
            id=DEMO_INCIDENT_1005_ID,
            organization_id=DEMO_ORG_MV_ID,
            battery_id=DEMO_BATTERIES["1005"][0],
            incident_type="DAMAGE_DISPUTE",
            severity="MEDIUM",
            status="RESOLVED",
            detected_source="MANUAL",
            resolved_at=now - timedelta(days=1),
            resolution="[DEMO DATA] Minor casing scuff verified as pre-existing; battery cleared for active service.",
        )
    )

    db.commit()
    return get_demo_summary(db)


def reset_demo_data(db: Session, actor_user_id: uuid.UUID | None = None) -> dict:
    """Safely delete ONLY demo-owned records and re-seed the synthetic dataset."""
    org_id_strs = [str(oid) for oid in DEMO_ORG_IDS]
    tables_with_org = [
        "approval_requests",
        "agent_runs",
        "evidence_references",
        "evidence_files",
        "custody_gaps",
        "reconciliation_sessions",
        "incidents",
        "handovers",
    ]
    for tbl in tables_with_org:
        db.execute(
            text(f"DELETE FROM {tbl} WHERE organization_id = ANY(:org_ids)"),
            {"org_ids": org_id_strs},
        )
    db.execute(
        text("UPDATE batteries SET current_custody_id = NULL WHERE organization_id = ANY(:org_ids)"),
        {"org_ids": org_id_strs},
    )
    db.execute(
        text("DELETE FROM investigation_steps WHERE incident_id IN (SELECT id FROM incidents WHERE organization_id = ANY(:org_ids))"),
        {"org_ids": org_id_strs},
    )
    db.execute(
        text("DELETE FROM custody_events WHERE battery_id IN (SELECT id FROM batteries WHERE organization_id = ANY(:org_ids))"),
        {"org_ids": org_id_strs},
    )
    db.execute(
        text("DELETE FROM custody_records WHERE accountable_org_id = ANY(:org_ids)"),
        {"org_ids": org_id_strs},
    )
    for tbl in ["batteries", "stations", "organization_memberships", "audit_logs"]:
        db.execute(
            text(f"DELETE FROM {tbl} WHERE organization_id = ANY(:org_ids)"),
            {"org_ids": org_id_strs},
        )
    db.execute(
        text("DELETE FROM organizations WHERE id = ANY(:org_ids)"),
        {"org_ids": org_id_strs},
    )
    if actor_user_id is not None:
        db.add(
            AuditLog(
                organization_id=None,
                actor_user_id=actor_user_id,
                action="DEMO_DATASET_RESET",
                entity_type="demo",
                entity_id=DEMO_ORG_MV_ID,
            )
        )
    db.commit()
    return seed_demo_data(db)


def get_demo_summary(db: Session) -> dict:
    """Return a judge-friendly summary of the synthetic demo dataset."""
    return {
        "is_demo_data": True,
        "organizations": [
            {"id": str(DEMO_ORG_MV_ID), "name": "MetroVolt Energy [DEMO DATA]", "role": "Battery Swapping Operator"},
            {"id": str(DEMO_ORG_RR_ID), "name": "RapidRide Mobility [DEMO DATA]", "role": "Fleet Operator"},
            {"id": str(DEMO_ORG_GR_ID), "name": "GreenRoute Swap Network [DEMO DATA]", "role": "Independent Station Operator"},
        ],
        "personas": [
            {"email": email, "name": name, "role": role, "password": DEMO_PASSWORD}
            for _k, (_uid, email, name, _oid, role) in DEMO_USERS.items()
        ],
        "scenario": {
            "title": "Where Did Battery BAT-MV-1003 Go?",
            "organization_id": str(DEMO_ORG_MV_ID),
            "battery_id": str(DEMO_BATTERIES["1003"][0]),
            "battery_serial": "BAT-MV-1003",
            "expected_station": "Connaught Place Swap Hub (CP-HUB-01)",
            "observed_station": "Noida Sector 62 Swap Station (N62-ST-03)",
            "handover_id": str(DEMO_HANDOVER_1003_ID),
            "incident_id": str(DEMO_INCIDENT_1003_ID),
            "gap_id": str(DEMO_GAP_1003_ID),
            "approval_id": str(DEMO_APPROVAL_1003_ID),
        },
    }
