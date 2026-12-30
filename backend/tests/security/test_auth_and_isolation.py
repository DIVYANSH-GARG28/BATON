import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.main import app
from app.models import Battery, Organization, OrganizationMembership, User, UserSession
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


def _create_user_with_org(
    db: Session,
    role: UserRole,
    is_active_membership: bool = True,
) -> tuple[User, Organization, str]:
    password = "StrongPassword123!"
    user = User(
        email=f"user-{uuid.uuid4().hex[:8]}@example.com",
        full_name="Test User",
        password_hash=hash_password(password),
    )
    org = Organization(name="Test Org", slug=f"org-{uuid.uuid4().hex[:8]}")
    db.add_all([user, org])
    db.flush()

    mem = OrganizationMembership(
        organization_id=org.id,
        user_id=user.id,
        role=role,
        is_active=is_active_membership,
    )
    db.add(mem)
    db.commit()
    return user, org, password


def _login(client: TestClient, email: str, password: str) -> dict:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return resp.json()


def test_unauthenticated_request_rejected(client: TestClient):
    resp = client.get("/api/v1/auth/me")
    assert resp.status_code == 401
    resp2 = client.get("/api/v1/batteries")
    assert resp2.status_code == 401


def test_revoked_session_and_refresh_rejected(client: TestClient, db_session: Session):
    user, org, pwd = _create_user_with_org(db_session, UserRole.ORG_ADMIN)
    tokens = _login(client, user.email, pwd)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200

    # Logout revokes session
    assert client.post("/api/v1/auth/logout", headers=headers).status_code == 204
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401

    # Refresh with revoked token fails
    ref_resp = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert ref_resp.status_code == 401


def test_expired_jwt_rejected(client: TestClient, db_session: Session):
    user, org, pwd = _create_user_with_org(db_session, UserRole.ORG_ADMIN)
    expired_token = jwt.encode(
        {
            "sub": str(user.id),
            "sid": str(uuid.uuid4()),
            "type": "access",
            "exp": int((datetime.now(timezone.utc) - timedelta(minutes=5)).timestamp()),
        },
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired_token}"})
    assert resp.status_code == 401


def test_inactive_membership_rejected(client: TestClient, db_session: Session):
    user, org, pwd = _create_user_with_org(db_session, UserRole.ORG_ADMIN, is_active_membership=False)
    tokens = _login(client, user.email, pwd)
    resp = client.get(
        "/api/v1/batteries",
        headers={
            "Authorization": f"Bearer {tokens['access_token']}",
            "X-Organization-Id": str(org.id),
        },
    )
    assert resp.status_code == 403


def test_insufficient_role_permission_rejected(client: TestClient, db_session: Session):
    user, org, pwd = _create_user_with_org(db_session, UserRole.DRIVER)
    tokens = _login(client, user.email, pwd)
    headers = {
        "Authorization": f"Bearer {tokens['access_token']}",
        "X-Organization-Id": str(org.id),
    }
    # DRIVER can read batteries
    assert client.get("/api/v1/batteries", headers=headers).status_code == 200
    # DRIVER cannot create batteries
    resp = client.post(
        "/api/v1/batteries",
        headers=headers,
        json={"serial_number": "SN-1", "qr_code": "QR-1", "battery_type": "LFP_48V"},
    )
    assert resp.status_code == 403


def test_cross_tenant_idor_and_org_manipulation_rejected(client: TestClient, db_session: Session):
    user_a, org_a, pwd_a = _create_user_with_org(db_session, UserRole.ORG_ADMIN)
    user_b, org_b, pwd_b = _create_user_with_org(db_session, UserRole.ORG_ADMIN)

    bat_b = Battery(
        organization_id=org_b.id,
        serial_number=f"SN-B-{uuid.uuid4().hex[:6]}",
        qr_code=f"QR-B-{uuid.uuid4().hex[:6]}",
        battery_type="LFP_48V",
    )
    db_session.add(bat_b)
    db_session.commit()

    tokens_a = _login(client, user_a.email, pwd_a)
    headers_a = {
        "Authorization": f"Bearer {tokens_a['access_token']}",
        "X-Organization-Id": str(org_a.id),
    }

    # UUID-based IDOR attempt on org B's battery
    assert client.get(f"/api/v1/batteries/{bat_b.id}", headers=headers_a).status_code == 404

    # Body organization_id manipulation attempt
    resp = client.post(
        "/api/v1/batteries",
        headers=headers_a,
        json={
            "serial_number": "SN-HIJACK",
            "qr_code": "QR-HIJACK",
            "battery_type": "LFP_48V",
            "organization_id": str(org_b.id),
        },
    )
    assert resp.status_code == 403

    # Header X-Organization-Id manipulation attempt
    headers_spoof = {
        "Authorization": f"Bearer {tokens_a['access_token']}",
        "X-Organization-Id": str(org_b.id),
    }
    assert client.get("/api/v1/batteries", headers=headers_spoof).status_code == 403


def test_multi_organization_user_isolation(client: TestClient, db_session: Session):
    user, org_a, pwd = _create_user_with_org(db_session, UserRole.ORG_ADMIN)
    org_b = Organization(name="Org B", slug=f"orgb-{uuid.uuid4().hex[:8]}")
    db_session.add(org_b)
    db_session.flush()
    db_session.add(
        OrganizationMembership(
            organization_id=org_b.id,
            user_id=user.id,
            role=UserRole.STATION_OPERATOR,
            is_active=True,
        )
    )
    bat_a = Battery(
        organization_id=org_a.id,
        serial_number=f"SN-A-{uuid.uuid4().hex[:6]}",
        qr_code=f"QR-A-{uuid.uuid4().hex[:6]}",
        battery_type="LFP_48V",
    )
    bat_b = Battery(
        organization_id=org_b.id,
        serial_number=f"SN-B-{uuid.uuid4().hex[:6]}",
        qr_code=f"QR-B-{uuid.uuid4().hex[:6]}",
        battery_type="LFP_48V",
    )
    db_session.add_all([bat_a, bat_b])
    db_session.commit()

    tokens = _login(client, user.email, pwd)

    resp_a = client.get(
        "/api/v1/batteries",
        headers={"Authorization": f"Bearer {tokens['access_token']}", "X-Organization-Id": str(org_a.id)},
    )
    assert resp_a.status_code == 200
    assert [b["id"] for b in resp_a.json()] == [str(bat_a.id)]

    resp_b = client.get(
        "/api/v1/batteries",
        headers={"Authorization": f"Bearer {tokens['access_token']}", "X-Organization-Id": str(org_b.id)},
    )
    assert resp_b.status_code == 200
    assert [b["id"] for b in resp_b.json()] == [str(bat_b.id)]
