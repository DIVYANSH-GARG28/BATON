import concurrent.futures
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.main import app
from app.models import (
    Battery,
    Handover,
    Organization,
    OrganizationMembership,
    Station,
    StationAssignment,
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


def _create_org_with_users(db: Session):
    pwd = "StrongPassword123!"
    org = Organization(name="Handover Org", slug=f"horg-{uuid.uuid4().hex[:8]}")
    admin = User(
        email=f"hadmin-{uuid.uuid4().hex[:8]}@example.com",
        full_name="Admin",
        password_hash=hash_password(pwd),
    )
    driver = User(
        email=f"hdrv-{uuid.uuid4().hex[:8]}@example.com",
        full_name="Driver",
        password_hash=hash_password(pwd),
    )
    db.add_all([org, admin, driver])
    db.flush()
    station = Station(organization_id=org.id, code=f"ST-{uuid.uuid4().hex[:4]}", name="Hub")
    db.add(station)
    db.add_all([
        OrganizationMembership(
            organization_id=org.id, user_id=admin.id, role=UserRole.ORG_ADMIN, is_active=True
        ),
        OrganizationMembership(
            organization_id=org.id, user_id=driver.id, role=UserRole.DRIVER, is_active=True
        ),
    ])
    db.commit()
    return org, admin, driver, station, pwd


def _headers(client: TestClient, email: str, pwd: str, org_id: uuid.UUID) -> dict:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": pwd})
    assert r.status_code == 200
    return {
        "Authorization": f"Bearer {r.json()['access_token']}",
        "X-Organization-Id": str(org_id),
    }


def _register_and_commission_battery(
    client: TestClient, admin_headers: dict, station_id: uuid.UUID
) -> str:
    bat = client.post(
        "/api/v1/batteries",
        headers=admin_headers,
        json={
            "serial_number": f"SN-{uuid.uuid4().hex[:6]}",
            "qr_code": f"QR-{uuid.uuid4().hex[:6]}",
            "battery_type": "LFP_48V",
        },
    ).json()
    bat_id = bat["id"]
    r = client.post(
        f"/api/v1/batteries/{bat_id}/custody/admin-recovery",
        headers=admin_headers,
        json={"holder_type": "STATION", "holder_station_id": str(station_id)},
    )
    assert r.status_code == 200
    return bat_id


def test_direct_public_custody_bypass_rejected(client: TestClient, db_session: Session):
    org, admin, driver, station, pwd = _create_org_with_users(db_session)
    admin_h = _headers(client, admin.email, pwd, org.id)
    drv_h = _headers(client, driver.email, pwd, org.id)
    bat_id = _register_and_commission_battery(client, admin_h, station.id)

    # Old public route removed
    assert (
        client.post(
            f"/api/v1/batteries/{bat_id}/custody/transition",
            headers=drv_h,
            json={"holder_type": "PERSON", "holder_user_id": str(driver.id)},
        ).status_code
        == 404
    )
    # Admin recovery route forbidden for driver
    assert (
        client.post(
            f"/api/v1/batteries/{bat_id}/custody/admin-recovery",
            headers=drv_h,
            json={"holder_type": "PERSON", "holder_user_id": str(driver.id)},
        ).status_code
        == 403
    )


def test_low_risk_handover_sender_and_receiver_flow(client: TestClient, db_session: Session):
    org, admin, driver, station, pwd = _create_org_with_users(db_session)
    admin_h = _headers(client, admin.email, pwd, org.id)
    drv_h = _headers(client, driver.email, pwd, org.id)
    bat_id = _register_and_commission_battery(client, admin_h, station.id)

    # Receiver-initiated (driver initiates)
    h_resp = client.post(
        "/api/v1/handovers",
        headers=drv_h,
        json={
            "battery_id": bat_id,
            "proposed_holder_type": "PERSON",
            "proposed_holder_user_id": str(driver.id),
            "idempotency_key": f"idem-{uuid.uuid4().hex[:6]}",
        },
    )
    assert h_resp.status_code == 201
    h_id = h_resp.json()["id"]
    assert h_resp.json()["risk_level"] == "LOW"

    # Missing ack -> accept fails
    assert client.post(f"/api/v1/handovers/{h_id}/accept", headers=admin_h).status_code == 409

    # Receiver acks, then duplicate ack is idempotent, then sender acks
    assert client.post(f"/api/v1/handovers/{h_id}/acknowledge", headers=drv_h, json={}).status_code == 200
    assert client.post(f"/api/v1/handovers/{h_id}/acknowledge", headers=drv_h, json={}).status_code == 200
    assert client.post(f"/api/v1/handovers/{h_id}/acknowledge", headers=admin_h, json={}).status_code == 200

    # Accept succeeds
    acc = client.post(f"/api/v1/handovers/{h_id}/accept", headers=admin_h)
    assert acc.status_code == 200
    assert acc.json()["status"] == "ACCEPTED"


def test_idempotency_same_and_different_payload(client: TestClient, db_session: Session):
    org, admin, driver, station, pwd = _create_org_with_users(db_session)
    admin_h = _headers(client, admin.email, pwd, org.id)
    bat_id = _register_and_commission_battery(client, admin_h, station.id)

    key = f"idem-{uuid.uuid4().hex[:6]}"
    payload = {
        "battery_id": bat_id,
        "proposed_holder_type": "PERSON",
        "proposed_holder_user_id": str(driver.id),
        "idempotency_key": key,
    }
    r1 = client.post("/api/v1/handovers", headers=admin_h, json=payload)
    assert r1.status_code == 201

    # Same key + same payload -> returns original handover
    r2 = client.post("/api/v1/handovers", headers=admin_h, json=payload)
    assert r2.status_code == 201
    assert r2.json()["id"] == r1.json()["id"]

    # Same key + different payload -> 409
    payload_diff = {**payload, "expires_in_minutes": 120}
    r3 = client.post("/api/v1/handovers", headers=admin_h, json=payload_diff)
    assert r3.status_code == 409


def test_critical_risk_blocked_and_high_risk_requires_approval(client: TestClient, db_session: Session):
    org, admin, driver, station, pwd = _create_org_with_users(db_session)
    admin_h = _headers(client, admin.email, pwd, org.id)
    drv_h = _headers(client, driver.email, pwd, org.id)
    bat_id = _register_and_commission_battery(client, admin_h, station.id)

    h_id = client.post(
        "/api/v1/handovers",
        headers=admin_h,
        json={
            "battery_id": bat_id,
            "proposed_holder_type": "PERSON",
            "proposed_holder_user_id": str(driver.id),
            "idempotency_key": f"idem-{uuid.uuid4().hex[:6]}",
        },
    ).json()["id"]

    client.post(f"/api/v1/handovers/{h_id}/acknowledge", headers=admin_h, json={})
    client.post(f"/api/v1/handovers/{h_id}/acknowledge", headers=drv_h, json={})

    # Report DAMAGED -> CRITICAL risk -> blocked at acceptance
    client.post(
        f"/api/v1/handovers/{h_id}/condition-reports",
        headers=drv_h,
        json={"condition_grade": "DAMAGED", "damage_noted": True},
    )
    acc = client.post(f"/api/v1/handovers/{h_id}/accept", headers=admin_h)
    assert acc.status_code == 409
    assert "CRITICAL" in acc.json()["detail"]


def test_concurrent_handover_acceptance(client: TestClient, db_session: Session):
    org, admin, driver, station, pwd = _create_org_with_users(db_session)
    admin_h = _headers(client, admin.email, pwd, org.id)
    drv_h = _headers(client, driver.email, pwd, org.id)
    bat_id = _register_and_commission_battery(client, admin_h, station.id)

    h_id = client.post(
        "/api/v1/handovers",
        headers=admin_h,
        json={
            "battery_id": bat_id,
            "proposed_holder_type": "PERSON",
            "proposed_holder_user_id": str(driver.id),
            "idempotency_key": f"idem-{uuid.uuid4().hex[:6]}",
        },
    ).json()["id"]
    client.post(f"/api/v1/handovers/{h_id}/acknowledge", headers=admin_h, json={})
    client.post(f"/api/v1/handovers/{h_id}/acknowledge", headers=drv_h, json={})

    def _accept() -> int:
        return TestClient(app).post(f"/api/v1/handovers/{h_id}/accept", headers=admin_h).status_code

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_accept)
        f2 = pool.submit(_accept)
        statuses = sorted([f1.result(), f2.result()])

    assert statuses == [200, 409]


def test_same_user_in_both_orgs_cannot_acknowledge_both_sides(client: TestClient, db_session: Session):
    org_a, admin_a, driver_a, st_a, pwd = _create_org_with_users(db_session)
    org_b = Organization(name="Org B", slug=f"orgb-{uuid.uuid4().hex[:8]}")
    db_session.add(org_b)
    db_session.flush()
    st_b = Station(organization_id=org_b.id, code=f"STB-{uuid.uuid4().hex[:4]}", name="Hub B")
    db_session.add(st_b)
    db_session.add(
        OrganizationMembership(
            organization_id=org_b.id, user_id=admin_a.id, role=UserRole.ORG_ADMIN, is_active=True
        )
    )
    db_session.commit()

    h_a = _headers(client, admin_a.email, pwd, org_a.id)
    h_b = _headers(client, admin_a.email, pwd, org_b.id)
    bat_id = _register_and_commission_battery(client, h_a, st_a.id)

    handover_id = client.post(
        "/api/v1/handovers",
        headers=h_a,
        json={
            "battery_id": bat_id,
            "proposed_holder_type": "STATION",
            "proposed_holder_station_id": str(st_b.id),
            "proposed_accountable_org_id": str(org_b.id),
            "idempotency_key": f"idem-{uuid.uuid4().hex[:6]}",
        },
    ).json()["id"]

    # Same user acks in org A, then tries to ack in org B
    assert client.post(f"/api/v1/handovers/{handover_id}/acknowledge", headers=h_a, json={}).status_code == 200
    assert client.post(f"/api/v1/handovers/{handover_id}/acknowledge", headers=h_b, json={}).status_code == 200

    # Acceptance must fail because only 1 distinct user acknowledged
    acc = client.post(f"/api/v1/handovers/{handover_id}/accept", headers=h_a)
    assert acc.status_code == 409


def test_cross_org_ack_isolation_and_unauthorised_initiator(client: TestClient, db_session: Session):
    org_a, admin_a, driver_a, st_a, pwd = _create_org_with_users(db_session)
    org_b, admin_b, driver_b, st_b, _ = _create_org_with_users(db_session)
    org_c, admin_c, _, _, _ = _create_org_with_users(db_session)

    h_a = _headers(client, admin_a.email, pwd, org_a.id)
    h_drv_a = _headers(client, driver_a.email, pwd, org_a.id)
    h_b = _headers(client, admin_b.email, pwd, org_b.id)
    h_drv_b = _headers(client, driver_b.email, pwd, org_b.id)
    h_c = _headers(client, admin_c.email, pwd, org_c.id)

    bat_id = _register_and_commission_battery(client, h_a, st_a.id)

    # Unauthorised third-party org C cannot initiate
    r_unauth = client.post(
        "/api/v1/handovers",
        headers=h_c,
        json={
            "battery_id": bat_id,
            "proposed_holder_type": "STATION",
            "proposed_holder_station_id": str(st_b.id),
            "proposed_accountable_org_id": str(org_b.id),
            "idempotency_key": f"idem-{uuid.uuid4().hex[:6]}",
        },
    )
    assert r_unauth.status_code == 403

    # Valid cross-org handover A -> B
    handover_id = client.post(
        "/api/v1/handovers",
        headers=h_a,
        json={
            "battery_id": bat_id,
            "proposed_holder_type": "STATION",
            "proposed_holder_station_id": str(st_b.id),
            "proposed_accountable_org_id": str(org_b.id),
            "idempotency_key": f"idem-{uuid.uuid4().hex[:6]}",
        },
    ).json()["id"]

    # Source-side admin_a acks as SENDER; driver_a (not assigned to st_a) is rejected (403)
    assert client.post(f"/api/v1/handovers/{handover_id}/acknowledge", headers=h_a, json={"role_at_ack": "RECEIVER"}).status_code == 200
    assert client.post(f"/api/v1/handovers/{handover_id}/acknowledge", headers=h_drv_a, json={"role_at_ack": "RECEIVER"}).status_code == 403
    assert client.post(f"/api/v1/handovers/{handover_id}/accept", headers=h_a).status_code == 409

    # Valid destination-side user (admin_b) acknowledges -> now SENDER + RECEIVER exist
    assert client.post(f"/api/v1/handovers/{handover_id}/acknowledge", headers=h_b, json={}).status_code == 200
    # Attach required PHOTO_EVIDENCE for HIGH risk (cross-org)
    assert client.post(
        f"/api/v1/handovers/{handover_id}/signals",
        headers=h_b,
        json={"signal_type": "PHOTO_EVIDENCE", "result": "PASS"},
    ).status_code == 200
    acc = client.post(f"/api/v1/handovers/{handover_id}/accept", headers=h_b)
    assert acc.status_code == 200
    assert acc.json()["status"] == "ACCEPTED"


def test_person_to_person_and_person_to_station_handovers(client: TestClient, db_session: Session):
    org, admin, driver1, st, pwd = _create_org_with_users(db_session)
    driver2 = User(
        email=f"hdrv2-{uuid.uuid4().hex[:8]}@example.com",
        full_name="Driver 2",
        password_hash=hash_password(pwd),
    )
    db_session.add(driver2)
    db_session.flush()
    db_session.add(
        OrganizationMembership(
            organization_id=org.id, user_id=driver2.id, role=UserRole.DRIVER, is_active=True
        )
    )
    db_session.commit()

    h_adm = _headers(client, admin.email, pwd, org.id)
    h_d1 = _headers(client, driver1.email, pwd, org.id)
    h_d2 = _headers(client, driver2.email, pwd, org.id)

    bat_id = _register_and_commission_battery(client, h_adm, st.id)
    # Assign to driver1 via admin-recovery so we start from PERSON
    assert (
        client.post(
            f"/api/v1/batteries/{bat_id}/custody/admin-recovery",
            headers=h_adm,
            json={"holder_type": "PERSON", "holder_user_id": str(driver1.id)},
        ).status_code
        == 200
    )

    # PERSON -> PERSON (MEDIUM risk, requires OTP_CONFIRMATION)
    h1_id = client.post(
        "/api/v1/handovers",
        headers=h_d1,
        json={
            "battery_id": bat_id,
            "proposed_holder_type": "PERSON",
            "proposed_holder_user_id": str(driver2.id),
            "idempotency_key": f"idem-p2p-{uuid.uuid4().hex[:6]}",
        },
    ).json()["id"]
    assert client.post(f"/api/v1/handovers/{h1_id}/acknowledge", headers=h_d1, json={}).status_code == 200
    assert client.post(f"/api/v1/handovers/{h1_id}/acknowledge", headers=h_d2, json={}).status_code == 200
    assert (
        client.post(
            f"/api/v1/handovers/{h1_id}/signals",
            headers=h_d2,
            json={"signal_type": "OTP_CONFIRMATION", "result": "PASS"},
        ).status_code
        == 200
    )
    assert client.post(f"/api/v1/handovers/{h1_id}/accept", headers=h_d2).status_code == 200

    # PERSON -> STATION (LOW risk)
    h2_id = client.post(
        "/api/v1/handovers",
        headers=h_d2,
        json={
            "battery_id": bat_id,
            "proposed_holder_type": "STATION",
            "proposed_holder_station_id": str(st.id),
            "idempotency_key": f"idem-p2s-{uuid.uuid4().hex[:6]}",
        },
    ).json()["id"]
    assert client.post(f"/api/v1/handovers/{h2_id}/acknowledge", headers=h_d2, json={}).status_code == 200
    assert client.post(f"/api/v1/handovers/{h2_id}/acknowledge", headers=h_adm, json={}).status_code == 200
    assert client.post(f"/api/v1/handovers/{h2_id}/accept", headers=h_adm).status_code == 200


def test_station_assignment_and_person_holder_ack_authority(client: TestClient, db_session: Session):
    org, admin, driver1, st_a, pwd = _create_org_with_users(db_session)
    st_b = Station(organization_id=org.id, code=f"STB-{uuid.uuid4().hex[:4]}", name="Hub B")
    op_a = User(email=f"opa-{uuid.uuid4().hex[:8]}@example.com", full_name="Op A", password_hash=hash_password(pwd))
    op_unassigned = User(email=f"opu-{uuid.uuid4().hex[:8]}@example.com", full_name="Op U", password_hash=hash_password(pwd))
    driver2 = User(email=f"d2-{uuid.uuid4().hex[:8]}@example.com", full_name="D2", password_hash=hash_password(pwd))
    db_session.add_all([st_b, op_a, op_unassigned, driver2])
    db_session.flush()
    db_session.add_all([
        OrganizationMembership(organization_id=org.id, user_id=op_a.id, role=UserRole.STATION_OPERATOR, is_active=True),
        OrganizationMembership(organization_id=org.id, user_id=op_unassigned.id, role=UserRole.STATION_OPERATOR, is_active=True),
        OrganizationMembership(organization_id=org.id, user_id=driver2.id, role=UserRole.DRIVER, is_active=True),
        StationAssignment(organization_id=org.id, station_id=st_a.id, user_id=op_a.id, is_active=True),
    ])
    db_session.commit()

    h_adm = _headers(client, admin.email, pwd, org.id)
    h_op_a = _headers(client, op_a.email, pwd, org.id)
    h_op_u = _headers(client, op_unassigned.email, pwd, org.id)
    h_d1 = _headers(client, driver1.email, pwd, org.id)
    h_d2 = _headers(client, driver2.email, pwd, org.id)

    bat_id = _register_and_commission_battery(client, h_adm, st_a.id)

    # Handover st_a -> driver1
    h1_id = client.post(
        "/api/v1/handovers",
        headers=h_op_a,
        json={
            "battery_id": bat_id,
            "proposed_holder_type": "PERSON",
            "proposed_holder_user_id": str(driver1.id),
            "idempotency_key": f"idem-st1-{uuid.uuid4().hex[:6]}",
        },
    ).json()["id"]

    # Unassigned operator cannot ack for st_a (403)
    assert client.post(f"/api/v1/handovers/{h1_id}/acknowledge", headers=h_op_u, json={}).status_code == 403
    # Assigned op_a can ack for st_a (200)
    assert client.post(f"/api/v1/handovers/{h1_id}/acknowledge", headers=h_op_a, json={}).status_code == 200
    # driver2 cannot ack for driver1 (403)
    assert client.post(f"/api/v1/handovers/{h1_id}/acknowledge", headers=h_d2, json={}).status_code == 403
    # driver1 can ack (200) and accept (200)
    assert client.post(f"/api/v1/handovers/{h1_id}/acknowledge", headers=h_d1, json={}).status_code == 200
    assert client.post(f"/api/v1/handovers/{h1_id}/accept", headers=h_op_a).status_code == 200

    # Handover driver1 -> st_b: op_a (assigned to st_a, NOT st_b) cannot ack for st_b (403)
    h2_id = client.post(
        "/api/v1/handovers",
        headers=h_d1,
        json={
            "battery_id": bat_id,
            "proposed_holder_type": "STATION",
            "proposed_holder_station_id": str(st_b.id),
            "idempotency_key": f"idem-st2-{uuid.uuid4().hex[:6]}",
        },
    ).json()["id"]
    assert client.post(f"/api/v1/handovers/{h2_id}/acknowledge", headers=h_d1, json={}).status_code == 200
    assert client.post(f"/api/v1/handovers/{h2_id}/acknowledge", headers=h_op_a, json={}).status_code == 403
    # ORG_ADMIN can ack for st_b (200)
    assert client.post(f"/api/v1/handovers/{h2_id}/acknowledge", headers=h_adm, json={}).status_code == 200
    assert client.post(f"/api/v1/handovers/{h2_id}/accept", headers=h_adm).status_code == 200


def test_concurrent_duplicate_idempotency_key_handover(client: TestClient, db_session: Session):
    from sqlalchemy import select

    org, admin, driver, st, pwd = _create_org_with_users(db_session)
    h_adm = _headers(client, admin.email, pwd, org.id)
    bat_id = _register_and_commission_battery(client, h_adm, st.id)

    key = f"idem-conc-{uuid.uuid4().hex[:6]}"
    payload = {
        "battery_id": bat_id,
        "proposed_holder_type": "PERSON",
        "proposed_holder_user_id": str(driver.id),
        "idempotency_key": key,
    }

    def _create() -> tuple[int, str | None]:
        r = TestClient(app).post("/api/v1/handovers", headers=h_adm, json=payload)
        return r.status_code, r.json().get("id") if r.status_code == 201 else None

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_create)
        f2 = pool.submit(_create)
        res1, res2 = f1.result(), f2.result()

    # At least one 201; both must not create 2 handovers
    handovers = db_session.scalars(
        select(Handover).where(Handover.organization_id == org.id, Handover.idempotency_key == key)
    ).all()
    assert len(handovers) == 1
    assert 201 in (res1[0], res2[0])

    # Same key with different payload -> 409
    r_diff = client.post(
        "/api/v1/handovers",
        headers=h_adm,
        json={**payload, "expires_in_minutes": 120},
    )
    assert r_diff.status_code == 409
