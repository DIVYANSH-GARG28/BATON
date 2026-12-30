import concurrent.futures
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.main import app
from app.models import (
    Battery,
    CustodyEvent,
    CustodyRecord,
    Fleet,
    Organization,
    OrganizationMembership,
    Station,
    User,
    Vehicle,
)
from app.models.enums import BatteryLifecycleStatus, CustodyStatus, HolderType, UserRole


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


def _setup_org_and_admin(db: Session) -> tuple[Organization, User, str]:
    pwd = "StrongPassword123!"
    org = Organization(name="Custody Org", slug=f"corg-{uuid.uuid4().hex[:8]}")
    admin = User(
        email=f"admin-{uuid.uuid4().hex[:8]}@example.com",
        full_name="Admin",
        password_hash=hash_password(pwd),
    )
    db.add_all([org, admin])
    db.flush()
    db.add(
        OrganizationMembership(
            organization_id=org.id,
            user_id=admin.id,
            role=UserRole.ORG_ADMIN,
            is_active=True,
        )
    )
    db.commit()
    return org, admin, pwd


def _auth_headers(client: TestClient, email: str, pwd: str, org_id: uuid.UUID) -> dict:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": pwd})
    assert resp.status_code == 200
    return {
        "Authorization": f"Bearer {resp.json()['access_token']}",
        "X-Organization-Id": str(org_id),
    }


def test_battery_registration_duplicate_and_qr_lookup(client: TestClient, db_session: Session):
    org, admin, pwd = _setup_org_and_admin(db_session)
    headers = _auth_headers(client, admin.email, pwd, org.id)

    sn = f"SN-{uuid.uuid4().hex[:6]}"
    qr = f"QR-{uuid.uuid4().hex[:6]}"
    r1 = client.post(
        "/api/v1/batteries",
        headers=headers,
        json={"serial_number": sn, "qr_code": qr, "battery_type": "LFP_48V"},
    )
    assert r1.status_code == 201
    bat_id = r1.json()["id"]

    # Duplicate serial/QR rejected
    r_dup = client.post(
        "/api/v1/batteries",
        headers=headers,
        json={"serial_number": sn, "qr_code": f"QR-OTHER-{uuid.uuid4().hex[:4]}", "battery_type": "LFP_48V"},
    )
    assert r_dup.status_code == 409

    # QR lookup works
    r_qr = client.get(f"/api/v1/batteries/by-qr/{qr}", headers=headers)
    assert r_qr.status_code == 200
    assert r_qr.json()["id"] == bat_id


def test_invalid_lifecycle_transition_rejected(client: TestClient, db_session: Session):
    org, admin, pwd = _setup_org_and_admin(db_session)
    headers = _auth_headers(client, admin.email, pwd, org.id)

    r = client.post(
        "/api/v1/batteries",
        headers=headers,
        json={
            "serial_number": f"SN-{uuid.uuid4().hex[:6]}",
            "qr_code": f"QR-{uuid.uuid4().hex[:6]}",
            "battery_type": "LFP_48V",
        },
    )
    bat_id = r.json()["id"]

    # ACTIVE -> RETIRED allowed
    r_ret = client.patch(
        f"/api/v1/batteries/{bat_id}/lifecycle",
        headers=headers,
        json={"lifecycle_status": "RETIRED"},
    )
    assert r_ret.status_code == 200

    # RETIRED -> ACTIVE rejected
    r_bad = client.patch(
        f"/api/v1/batteries/{bat_id}/lifecycle",
        headers=headers,
        json={"lifecycle_status": "ACTIVE"},
    )
    assert r_bad.status_code == 409


def test_station_to_driver_to_station_custody_and_history(client: TestClient, db_session: Session):
    org, admin, pwd = _setup_org_and_admin(db_session)
    driver = User(
        email=f"drv-{uuid.uuid4().hex[:8]}@example.com",
        full_name="Driver 1",
        password_hash=hash_password("Pass123!"),
    )
    station = Station(organization_id=org.id, code=f"ST-{uuid.uuid4().hex[:4]}", name="Hub 1")
    fleet = Fleet(organization_id=org.id, name=f"Fleet-{uuid.uuid4().hex[:4]}")
    db_session.add_all([driver, station, fleet])
    db_session.flush()
    db_session.add(
        OrganizationMembership(
            organization_id=org.id, user_id=driver.id, role=UserRole.DRIVER, is_active=True
        )
    )
    vehicle = Vehicle(
        organization_id=org.id, fleet_id=fleet.id, registration_number=f"KA01-{uuid.uuid4().hex[:4]}"
    )
    db_session.add(vehicle)
    db_session.commit()

    headers = _auth_headers(client, admin.email, pwd, org.id)
    bat = client.post(
        "/api/v1/batteries",
        headers=headers,
        json={
            "serial_number": f"SN-{uuid.uuid4().hex[:6]}",
            "qr_code": f"QR-{uuid.uuid4().hex[:6]}",
            "battery_type": "LFP_48V",
        },
    ).json()
    bat_id = bat["id"]

    # 1. Assign to Station
    t1 = client.post(
        f"/api/v1/batteries/{bat_id}/custody/admin-recovery",
        headers=headers,
        json={"holder_type": "STATION", "holder_station_id": str(station.id)},
    )
    assert t1.status_code == 200
    assert t1.json()["version"] == 2
    assert t1.json()["current_custody"]["holder_type"] == "STATION"

    # 2. Station -> Driver (with fleet & vehicle)
    t2 = client.post(
        f"/api/v1/batteries/{bat_id}/custody/admin-recovery",
        headers=headers,
        json={
            "holder_type": "PERSON",
            "holder_user_id": str(driver.id),
            "fleet_id": str(fleet.id),
            "vehicle_id": str(vehicle.id),
            "expected_version": 2,
        },
    )
    assert t2.status_code == 200
    assert t2.json()["version"] == 3
    assert t2.json()["current_custody"]["holder_user_id"] == str(driver.id)

    # Check history: 2 records (1 ENDED, 1 ACTIVE), 2 append-only events
    hist = client.get(f"/api/v1/batteries/{bat_id}/custody-history", headers=headers).json()
    assert len(hist["records"]) == 2
    assert sum(1 for r in hist["records"] if r["status"] == "ACTIVE") == 1
    assert len(hist["events"]) == 2


def test_concurrent_custody_transitions_one_succeeds_one_conflicts(client: TestClient, db_session: Session):
    org, admin, pwd = _setup_org_and_admin(db_session)
    st1 = Station(organization_id=org.id, code=f"ST1-{uuid.uuid4().hex[:4]}", name="Hub 1")
    st2 = Station(organization_id=org.id, code=f"ST2-{uuid.uuid4().hex[:4]}", name="Hub 2")
    db_session.add_all([st1, st2])
    db_session.commit()

    headers = _auth_headers(client, admin.email, pwd, org.id)
    bat = client.post(
        "/api/v1/batteries",
        headers=headers,
        json={
            "serial_number": f"SN-{uuid.uuid4().hex[:6]}",
            "qr_code": f"QR-{uuid.uuid4().hex[:6]}",
            "battery_type": "LFP_48V",
        },
    ).json()
    bat_id = bat["id"]

    def _do_transition(station_id: uuid.UUID) -> int:
        c = TestClient(app)
        resp = c.post(
            f"/api/v1/batteries/{bat_id}/custody/admin-recovery",
            headers=headers,
            json={
                "holder_type": "STATION",
                "holder_station_id": str(station_id),
                "expected_version": 1,
            },
        )
        return resp.status_code

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_do_transition, st1.id)
        f2 = pool.submit(_do_transition, st2.id)
        statuses = sorted([f1.result(), f2.result()])

    assert statuses == [200, 409]


def test_refresh_token_reuse_detected(client: TestClient, db_session: Session):
    org, admin, pwd = _setup_org_and_admin(db_session)
    r1 = client.post("/api/v1/auth/login", json={"email": admin.email, "password": pwd})
    old_refresh = r1.json()["refresh_token"]

    # Rotate once
    r2 = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert r2.status_code == 200

    # Reusing old refresh token must fail
    r_reuse = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert r_reuse.status_code == 401
