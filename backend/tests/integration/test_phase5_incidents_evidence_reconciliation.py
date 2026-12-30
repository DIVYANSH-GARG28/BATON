import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.adapters.storage import storage_adapter
from app.core.config import settings
from app.core.security import hash_password
from app.main import app
from app.models import Organization, OrganizationMembership, Station, StationAssignment, User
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
    org = Organization(name="Phase5 Org", slug=f"p5-{uuid.uuid4().hex[:8]}")
    admin = User(email=f"p5adm-{uuid.uuid4().hex[:8]}@example.com", full_name="Admin", password_hash=hash_password(pwd))
    op = User(email=f"p5op-{uuid.uuid4().hex[:8]}@example.com", full_name="Op", password_hash=hash_password(pwd))
    db.add_all([org, admin, op])
    db.flush()
    st1 = Station(organization_id=org.id, code=f"ST1-{uuid.uuid4().hex[:4]}", name="Hub 1")
    st2 = Station(organization_id=org.id, code=f"ST2-{uuid.uuid4().hex[:4]}", name="Hub 2")
    db.add_all([st1, st2])
    db.flush()
    db.add_all([
        OrganizationMembership(organization_id=org.id, user_id=admin.id, role=UserRole.ORG_ADMIN, is_active=True),
        OrganizationMembership(organization_id=org.id, user_id=op.id, role=UserRole.STATION_OPERATOR, is_active=True),
        StationAssignment(organization_id=org.id, station_id=st2.id, user_id=op.id, is_active=True),
    ])
    db.commit()
    return org, admin, op, st1, st2, pwd


def _headers(client: TestClient, email: str, pwd: str, org_id: uuid.UUID) -> dict:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": pwd})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}", "X-Organization-Id": str(org_id)}


def test_incident_lifecycle_and_unauthorised_resolution(client: TestClient, db_session: Session):
    org, admin, op, st1, st2, pwd = _setup_org(db_session)
    h_adm = _headers(client, admin.email, pwd, org.id)
    h_op = _headers(client, op.email, pwd, org.id)

    bat = client.post(
        "/api/v1/batteries",
        headers=h_adm,
        json={"serial_number": f"SN-{uuid.uuid4().hex[:6]}", "qr_code": f"QR-{uuid.uuid4().hex[:6]}", "battery_type": "LFP_48V"},
    ).json()

    inc = client.post(
        "/api/v1/incidents",
        headers=h_op,
        json={"battery_id": bat["id"], "incident_type": "MISSING_BATTERY", "severity": "HIGH"},
    )
    assert inc.status_code == 201
    inc_id = inc.json()["id"]

    # Operator cannot resolve (403)
    assert (
        client.post(f"/api/v1/incidents/{inc_id}/resolve", headers=h_op, json={"resolution": "Closed"}).status_code
        == 403
    )

    # Admin can resolve (200)
    res = client.post(f"/api/v1/incidents/{inc_id}/resolve", headers=h_adm, json={"resolution": "Found at hub"})
    assert res.status_code == 200
    assert res.json()["status"] == "RESOLVED"


def test_evidence_upload_checksum_and_cross_tenant_isolation(client: TestClient, db_session: Session):
    org_a, admin_a, _, _, _, pwd = _setup_org(db_session)
    org_b, admin_b, _, _, _, _ = _setup_org(db_session)
    h_a = _headers(client, admin_a.email, pwd, org_a.id)
    h_b = _headers(client, admin_b.email, pwd, org_b.id)

    ev = client.post(
        "/api/v1/evidence",
        headers=h_a,
        json={"file_name": "damage.txt", "content_type": "text/plain", "content_utf8": "scratch on casing"},
    )
    assert ev.status_code == 201
    ev_id = ev.json()["id"]
    assert len(ev.json()["checksum_sha256"]) == 64

    # Cross-tenant access rejected (404)
    assert client.get(f"/api/v1/evidence/{ev_id}", headers=h_b).status_code == 404

    # Tenant-scoped listing: org_a sees ev_id, org_b sees empty
    list_a = client.get("/api/v1/evidence", headers=h_a)
    assert list_a.status_code == 200
    assert any(item["id"] == ev_id for item in list_a.json())

    list_b = client.get("/api/v1/evidence", headers=h_b)
    assert list_b.status_code == 200
    assert list_b.json() == []


def test_reconciliation_mismatch_creates_incident_and_gap_without_mutating_custody(
    client: TestClient, db_session: Session
):
    org, admin, op, st1, st2, pwd = _setup_org(db_session)
    h_adm = _headers(client, admin.email, pwd, org.id)
    h_op = _headers(client, op.email, pwd, org.id)

    bat = client.post(
        "/api/v1/batteries",
        headers=h_adm,
        json={"serial_number": f"SN-{uuid.uuid4().hex[:6]}", "qr_code": f"QR-{uuid.uuid4().hex[:6]}", "battery_type": "LFP_48V"},
    ).json()
    bat_id = bat["id"]

    # Recorded custody is at st1
    assert (
        client.post(
            f"/api/v1/batteries/{bat_id}/custody/admin-recovery",
            headers=h_adm,
            json={"holder_type": "STATION", "holder_station_id": str(st1.id)},
        ).status_code
        == 200
    )

    # Physical reconciliation at st2 -> MISMATCH
    rec = client.post(
        "/api/v1/reconciliations",
        headers=h_op,
        json={"station_id": str(st2.id), "battery_id": bat_id, "observed_condition": "GOOD"},
    )
    assert rec.status_code == 201
    assert rec.json()["status"] == "MISMATCH"
    assert rec.json()["incident_id"] is not None
    assert rec.json()["gap_id"] is not None

    # Recorded custody must NOT be silently modified (still st1)
    bat_after = client.get(f"/api/v1/batteries/{bat_id}", headers=h_adm).json()
    assert bat_after["current_custody"]["holder_station_id"] == str(st1.id)

    # Unassigned operator at st1 cannot reconcile at st1 (403)
    rec_unauth = client.post(
        "/api/v1/reconciliations",
        headers=h_op,
        json={"station_id": str(st1.id), "battery_id": bat_id, "observed_condition": "GOOD"},
    )
    assert rec_unauth.status_code == 403


def test_evidence_validation_checksum_tamper_and_resolved_incident_immutability(
    client: TestClient, db_session: Session
):
    org, admin, op, st1, st2, pwd = _setup_org(db_session)
    h_adm = _headers(client, admin.email, pwd, org.id)

    # Unsupported content type rejected (415)
    bad_ev = client.post(
        "/api/v1/evidence",
        headers=h_adm,
        json={"file_name": "script.sh", "content_type": "application/x-sh", "content_utf8": "echo hi"},
    )
    assert bad_ev.status_code == 415

    # Valid upload + checksum verification
    good_ev = client.post(
        "/api/v1/evidence",
        headers=h_adm,
        json={"file_name": "note.txt", "content_type": "text/plain", "content_utf8": "original"},
    ).json()
    assert storage_adapter.verify_checksum(good_ev["storage_key"], good_ev["checksum_sha256"]) is True
    assert storage_adapter.verify_checksum(good_ev["storage_key"], "0" * 64) is False

    # Resolved incident rejects further actions (409)
    bat = client.post(
        "/api/v1/batteries",
        headers=h_adm,
        json={"serial_number": f"SN-{uuid.uuid4().hex[:6]}", "qr_code": f"QR-{uuid.uuid4().hex[:6]}", "battery_type": "LFP_48V"},
    ).json()
    inc_id = client.post(
        "/api/v1/incidents",
        headers=h_adm,
        json={"battery_id": bat["id"], "incident_type": "DAMAGE_DISPUTE", "severity": "MEDIUM"},
    ).json()["id"]
    assert client.post(f"/api/v1/incidents/{inc_id}/resolve", headers=h_adm, json={"resolution": "Done"}).status_code == 200
    assert (
        client.post(f"/api/v1/incidents/{inc_id}/actions", headers=h_adm, json={"action_type": "NOTE"}).status_code
        == 409
    )


def test_station_listing_search_and_tenant_isolation(client: TestClient, db_session: Session):
    org_a, admin_a, _, st1, st2, pwd = _setup_org(db_session)
    org_b, admin_b, _, _, _, _ = _setup_org(db_session)
    h_a = _headers(client, admin_a.email, pwd, org_a.id)
    h_b = _headers(client, admin_b.email, pwd, org_b.id)

    res_a = client.get("/api/v1/stations", headers=h_a)
    assert res_a.status_code == 200
    ids_a = {s["id"] for s in res_a.json()}
    assert {str(st1.id), str(st2.id)} == ids_a

    # Search by code
    res_search = client.get(f"/api/v1/stations?search={st1.code}", headers=h_a)
    assert res_search.status_code == 200
    assert [s["id"] for s in res_search.json()] == [str(st1.id)]

    # Cross-tenant isolation: org_b cannot see org_a stations
    res_b = client.get("/api/v1/stations", headers=h_b)
    assert res_b.status_code == 200
    ids_b = {s["id"] for s in res_b.json()}
    assert ids_a.isdisjoint(ids_b)
