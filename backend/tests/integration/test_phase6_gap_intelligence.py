import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.main import app
from app.models import (
    Handover,
    Organization,
    OrganizationMembership,
    Station,
    User,
)
from app.models.enums import UserRole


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
    reason="PostgreSQL is not reachable on DATABASE_URL",
)


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def db_session():
    engine = create_engine(settings.database_url, pool_pre_ping=True)
    with Session(engine) as session:
        yield session


def _setup_org(db: Session):
    pwd = "StrongPassword123!"
    org = Organization(name="Gap Org", slug=f"gorg-{uuid.uuid4().hex[:8]}")
    admin = User(email=f"gadm-{uuid.uuid4().hex[:8]}@example.com", full_name="Admin", password_hash=hash_password(pwd))
    driver = User(email=f"gdrv-{uuid.uuid4().hex[:8]}@example.com", full_name="Driver", password_hash=hash_password(pwd))
    db.add_all([org, admin, driver])
    db.flush()
    st = Station(organization_id=org.id, code=f"GST-{uuid.uuid4().hex[:4]}", name="Hub")
    db.add(st)
    db.add_all([
        OrganizationMembership(organization_id=org.id, user_id=admin.id, role=UserRole.ORG_ADMIN, is_active=True),
        OrganizationMembership(organization_id=org.id, user_id=driver.id, role=UserRole.DRIVER, is_active=True),
    ])
    db.commit()
    return org, admin, driver, st, pwd


def _headers(client: TestClient, email: str, pwd: str, org_id: uuid.UUID) -> dict:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": pwd})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}", "X-Organization-Id": str(org_id)}


def test_acknowledgment_condition_and_idempotent_gap_detection(client: TestClient, db_session: Session):
    org, admin, driver, st, pwd = _setup_org(db_session)
    h_adm = _headers(client, admin.email, pwd, org.id)
    h_drv = _headers(client, driver.email, pwd, org.id)

    bat = client.post(
        "/api/v1/batteries",
        headers=h_adm,
        json={"serial_number": f"SN-{uuid.uuid4().hex[:6]}", "qr_code": f"QR-{uuid.uuid4().hex[:6]}", "battery_type": "LFP_48V"},
    ).json()
    bat_id = bat["id"]
    client.post(
        f"/api/v1/batteries/{bat_id}/custody/admin-recovery",
        headers=h_adm,
        json={"holder_type": "STATION", "holder_station_id": str(st.id)},
    )

    h_id = client.post(
        "/api/v1/handovers",
        headers=h_adm,
        json={
            "battery_id": bat_id,
            "proposed_holder_type": "PERSON",
            "proposed_holder_user_id": str(driver.id),
            "idempotency_key": f"idem-{uuid.uuid4().hex[:6]}",
        },
    ).json()["id"]

    # Add damage report -> CONDITION_GAP
    client.post(
        f"/api/v1/handovers/{h_id}/condition-reports",
        headers=h_drv,
        json={"condition_grade": "FAIR", "damage_noted": True},
    )

    # Expire handover -> ACKNOWLEDGMENT_GAP
    h_obj = db_session.scalar(select(Handover).where(Handover.id == uuid.UUID(h_id)))
    h_obj.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    db_session.commit()

    # First detection finds ACKNOWLEDGMENT_GAP + CONDITION_GAP
    d1 = client.post(f"/api/v1/gaps/detect?battery_id={bat_id}", headers=h_adm).json()
    types_1 = {g["gap_type"] for g in d1}
    assert {"ACKNOWLEDGMENT_GAP", "CONDITION_GAP"}.issubset(types_1)

    # Repeated detection is idempotent (0 new gaps created)
    d2 = client.post(f"/api/v1/gaps/detect?battery_id={bat_id}", headers=h_adm).json()
    assert len(d2) == 0

    # Resolve ACKNOWLEDGMENT_GAP, then re-detect -> reopens
    ack_gap = next(g for g in d1 if g["gap_type"] == "ACKNOWLEDGMENT_GAP")
    res = client.post(
        f"/api/v1/gaps/{ack_gap['id']}/resolve",
        headers=h_adm,
        json={"resolution_notes": "Investigated"},
    )
    assert res.status_code == 200
    assert res.json()["status"] == "RESOLVED"

    d3 = client.post(f"/api/v1/gaps/detect?battery_id={bat_id}", headers=h_adm).json()
    assert len(d3) == 1
    assert d3[0]["gap_type"] == "ACKNOWLEDGMENT_GAP"


def test_identity_gap_and_tenant_isolation(client: TestClient, db_session: Session):
    org_a, admin_a, driver_a, st_a, pwd = _setup_org(db_session)
    org_b, admin_b, _, _, _ = _setup_org(db_session)
    h_a = _headers(client, admin_a.email, pwd, org_a.id)
    h_b = _headers(client, admin_b.email, pwd, org_b.id)

    bat = client.post(
        "/api/v1/batteries",
        headers=h_a,
        json={"serial_number": f"SN-{uuid.uuid4().hex[:6]}", "qr_code": f"QR-{uuid.uuid4().hex[:6]}", "battery_type": "LFP_48V"},
    ).json()
    bat_id = bat["id"]
    client.post(
        f"/api/v1/batteries/{bat_id}/custody/admin-recovery",
        headers=h_a,
        json={"holder_type": "STATION", "holder_station_id": str(st_a.id)},
    )

    client.post(
        "/api/v1/handovers",
        headers=h_a,
        json={
            "battery_id": bat_id,
            "proposed_holder_type": "PERSON",
            "proposed_holder_user_id": str(driver_a.id),
            "idempotency_key": f"idem-{uuid.uuid4().hex[:6]}",
        },
    )

    # Deactivate driver_a membership -> IDENTITY_GAP
    mem = db_session.scalar(
        select(OrganizationMembership).where(
            OrganizationMembership.organization_id == org_a.id,
            OrganizationMembership.user_id == driver_a.id,
        )
    )
    mem.is_active = False
    db_session.commit()

    detected = client.post(f"/api/v1/gaps/detect?battery_id={bat_id}", headers=h_a).json()
    assert any(g["gap_type"] == "IDENTITY_GAP" for g in detected)

    gap_id = detected[0]["id"]
    # Cross-tenant read rejected (404)
    assert client.get(f"/api/v1/gaps/{gap_id}", headers=h_b).status_code == 404


def test_concurrent_gap_detection_and_false_positive_prevention(client: TestClient, db_session: Session):
    import concurrent.futures

    org, admin, driver, st, pwd = _setup_org(db_session)
    h_adm = _headers(client, admin.email, pwd, org.id)
    h_drv = _headers(client, driver.email, pwd, org.id)

    bat = client.post(
        "/api/v1/batteries",
        headers=h_adm,
        json={"serial_number": f"SN-{uuid.uuid4().hex[:6]}", "qr_code": f"QR-{uuid.uuid4().hex[:6]}", "battery_type": "LFP_48V"},
    ).json()
    bat_id = bat["id"]
    client.post(
        f"/api/v1/batteries/{bat_id}/custody/admin-recovery",
        headers=h_adm,
        json={"holder_type": "STATION", "holder_station_id": str(st.id)},
    )

    # Valid accepted handover -> 0 gaps (false-positive prevention)
    h_id = client.post(
        "/api/v1/handovers",
        headers=h_adm,
        json={
            "battery_id": bat_id,
            "proposed_holder_type": "PERSON",
            "proposed_holder_user_id": str(driver.id),
            "idempotency_key": f"idem-ok-{uuid.uuid4().hex[:6]}",
        },
    ).json()["id"]
    client.post(f"/api/v1/handovers/{h_id}/acknowledge", headers=h_adm, json={})
    client.post(f"/api/v1/handovers/{h_id}/acknowledge", headers=h_drv, json={})
    assert client.post(f"/api/v1/handovers/{h_id}/accept", headers=h_adm).status_code == 200
    assert client.post(f"/api/v1/gaps/detect?battery_id={bat_id}", headers=h_adm).json() == []

    # Unauthorised driver cannot resolve gaps (403)
    h2_id = client.post(
        "/api/v1/handovers",
        headers=h_drv,
        json={
            "battery_id": bat_id,
            "proposed_holder_type": "STATION",
            "proposed_holder_station_id": str(st.id),
            "idempotency_key": f"idem-exp-{uuid.uuid4().hex[:6]}",
        },
    ).json()["id"]
    h2_obj = db_session.scalar(select(Handover).where(Handover.id == uuid.UUID(h2_id)))
    h2_obj.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    db_session.commit()

    def _detect() -> int:
        return TestClient(app).post(f"/api/v1/gaps/detect?battery_id={bat_id}", headers=h_adm).status_code

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_detect)
        f2 = pool.submit(_detect)
        assert [f1.result(), f2.result()] == [200, 200]

    gaps = client.get("/api/v1/gaps?status_filter=OPEN", headers=h_adm).json()
    bat_gaps = [g for g in gaps if g["battery_id"] == bat_id]
    assert len(bat_gaps) == 1
    assert client.post(
        f"/api/v1/gaps/{bat_gaps[0]['id']}/resolve",
        headers=h_drv,
        json={"resolution_notes": "Attempt"},
    ).status_code == 403


def test_cancelled_handover_no_gap_and_reconciliation_classes(client: TestClient, db_session: Session):
    org, admin, driver, st, pwd = _setup_org(db_session)
    h_adm = _headers(client, admin.email, pwd, org.id)

    bat = client.post(
        "/api/v1/batteries",
        headers=h_adm,
        json={"serial_number": f"SN-{uuid.uuid4().hex[:6]}", "qr_code": f"QR-{uuid.uuid4().hex[:6]}", "battery_type": "LFP_48V"},
    ).json()
    bat_id = bat["id"]

    # Reconciliation without custody -> CUSTODY_RECORD_CONFLICT
    rec = client.post(
        "/api/v1/reconciliations",
        headers=h_adm,
        json={"station_id": str(st.id), "battery_id": bat_id, "observed_condition": "GOOD"},
    )
    assert rec.status_code == 201
    assert rec.json()["status"] == "MISMATCH"

    # Cancelled handover -> 0 ACKNOWLEDGMENT_GAP
    client.post(
        f"/api/v1/batteries/{bat_id}/custody/admin-recovery",
        headers=h_adm,
        json={"holder_type": "STATION", "holder_station_id": str(st.id)},
    )
    h_id = client.post(
        "/api/v1/handovers",
        headers=h_adm,
        json={
            "battery_id": bat_id,
            "proposed_holder_type": "PERSON",
            "proposed_holder_user_id": str(driver.id),
            "idempotency_key": f"idem-can-{uuid.uuid4().hex[:6]}",
        },
    ).json()["id"]
    assert client.post(f"/api/v1/handovers/{h_id}/cancel", headers=h_adm).status_code == 200
    gaps = client.post(f"/api/v1/gaps/detect?battery_id={bat_id}", headers=h_adm).json()
    assert not any(g["gap_type"] == "ACKNOWLEDGMENT_GAP" for g in gaps)
