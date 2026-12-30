import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.permissions import OrgContext
from app.core.security import hash_password
from app.main import app
from app.models import Organization, OrganizationMembership, User, UserSession
from app.models.enums import ApprovalStatus, UserRole
from app.services.investigation_service import run_investigation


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
    org = Organization(name="AI Org", slug=f"aiorg-{uuid.uuid4().hex[:8]}")
    admin = User(email=f"aiadm-{uuid.uuid4().hex[:8]}@example.com", full_name="Admin", password_hash=hash_password(pwd))
    driver = User(email=f"aidrv-{uuid.uuid4().hex[:8]}@example.com", full_name="Driver", password_hash=hash_password(pwd))
    db.add_all([org, admin, driver])
    db.flush()
    mem_adm = OrganizationMembership(organization_id=org.id, user_id=admin.id, role=UserRole.ORG_ADMIN, is_active=True)
    mem_drv = OrganizationMembership(organization_id=org.id, user_id=driver.id, role=UserRole.DRIVER, is_active=True)
    db.add_all([mem_adm, mem_drv])
    db.commit()
    return org, admin, driver, mem_adm, pwd


def _headers(client: TestClient, email: str, pwd: str, org_id: uuid.UUID) -> dict:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": pwd})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}", "X-Organization-Id": str(org_id)}


class _MockMultiStepProvider:
    model_name = "mock-gemini"

    def __init__(self, incident_id: str, battery_id: str):
        self.incident_id = incident_id
        self.battery_id = battery_id
        self.calls = 0

    def next_step(self, context: dict) -> dict:
        self.calls += 1
        if self.calls == 1:
            return {"action": "tool_call", "tool_name": "get_incident_details", "tool_input": {"incident_id": self.incident_id}}
        if self.calls == 2:
            return {
                "action": "tool_call",
                "tool_name": "request_human_approval",
                "tool_input": {"incident_id": self.incident_id, "action_type": "QUARANTINE_BATTERY", "payload": {"battery_id": self.battery_id}},
            }
        return {
            "action": "final",
            "findings": {
                "verified_facts": ["Incident recorded in DB"],
                "participant_claims": [],
                "available_evidence": [],
                "missing_evidence": ["Station CCTV"],
                "inferences": ["Requires human review"],
                "recommended_next_steps": ["Approve quarantine"],
                "source_record_ids": [self.incident_id],
            },
        }


class _InfiniteToolProvider:
    model_name = "mock-loop"

    def next_step(self, context: dict) -> dict:
        return {"action": "tool_call", "tool_name": "unknown_tool", "tool_input": {}}


def test_ai_unavailable_when_no_api_key(client: TestClient, db_session: Session):
    org, admin, _, _, pwd = _setup_org(db_session)
    h_adm = _headers(client, admin.email, pwd, org.id)
    bat = client.post(
        "/api/v1/batteries",
        headers=h_adm,
        json={"serial_number": f"SN-{uuid.uuid4().hex[:6]}", "qr_code": f"QR-{uuid.uuid4().hex[:6]}", "battery_type": "LFP_48V"},
    ).json()
    inc_id = client.post(
        "/api/v1/incidents",
        headers=h_adm,
        json={"battery_id": bat["id"], "incident_type": "MISSING_BATTERY", "severity": "HIGH"},
    ).json()["id"]

    res = client.post(f"/api/v1/investigations/incidents/{inc_id}/run", headers=h_adm)
    assert res.status_code == 200
    assert res.json()["status"] == "AI_UNAVAILABLE"


def test_multi_step_agent_and_approval_tamper_protection(client: TestClient, db_session: Session):
    org, admin, driver, mem_adm, pwd = _setup_org(db_session)
    h_adm = _headers(client, admin.email, pwd, org.id)
    h_drv = _headers(client, driver.email, pwd, org.id)

    bat = client.post(
        "/api/v1/batteries",
        headers=h_adm,
        json={"serial_number": f"SN-{uuid.uuid4().hex[:6]}", "qr_code": f"QR-{uuid.uuid4().hex[:6]}", "battery_type": "LFP_48V"},
    ).json()
    inc_id = client.post(
        "/api/v1/incidents",
        headers=h_adm,
        json={"battery_id": bat["id"], "incident_type": "MISSING_BATTERY", "severity": "HIGH"},
    ).json()["id"]

    org_ctx = OrgContext(
        user=admin,
        session=UserSession(id=uuid.uuid4(), user_id=admin.id, refresh_token_hash="x", expires_at=admin.created_at),
        organization_id=org.id,
        membership=mem_adm,
        permissions={"investigation:run", "investigation:approve", "incident:read"},
    )
    res = run_investigation(
        db_session,
        org_ctx,
        uuid.UUID(inc_id),
        provider=_MockMultiStepProvider(inc_id, bat["id"]),
    )
    assert res["status"] == "COMPLETED"
    assert res["findings"]["verified_facts"] == ["Incident recorded in DB"]

    # Budget exhaustion test
    res_budget = run_investigation(
        db_session,
        org_ctx,
        uuid.UUID(inc_id),
        provider=_InfiniteToolProvider(),
        max_tool_calls=2,
    )
    assert res_budget["status"] == "FAILED"
    assert "budget" in res_budget["error"].lower()

    # Verify approval request tamper & replay protection
    run_detail = client.get(f"/api/v1/investigations/runs/{res['run_id']}", headers=h_adm).json()
    assert len(run_detail["tool_calls"]) == 2

    from app.models import ApprovalRequest
    from sqlalchemy import select

    req = db_session.scalar(select(ApprovalRequest).where(ApprovalRequest.incident_id == uuid.UUID(inc_id)))
    assert req is not None

    # Driver cannot approve (403)
    assert (
        client.post(
            f"/api/v1/investigations/approvals/{req.id}/review",
            headers=h_drv,
            json={"decision": "APPROVED", "expected_action_type": "QUARANTINE_BATTERY", "expected_payload": {"battery_id": bat["id"]}},
        ).status_code
        == 403
    )

    # Requester (admin) cannot self-approve or self-reject (403) and request remains PENDING
    assert (
        client.post(
            f"/api/v1/investigations/approvals/{req.id}/review",
            headers=h_adm,
            json={"decision": "APPROVED", "expected_action_type": "QUARANTINE_BATTERY", "expected_payload": {"battery_id": bat["id"]}},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/investigations/approvals/{req.id}/review",
            headers=h_adm,
            json={"decision": "REJECTED", "expected_action_type": "QUARANTINE_BATTERY", "expected_payload": {"battery_id": bat["id"]}},
        ).status_code
        == 403
    )

    # Create independent authorised reviewer
    reviewer = User(email=f"airev-{uuid.uuid4().hex[:8]}@example.com", full_name="Reviewer", password_hash=hash_password(pwd))
    db_session.add(reviewer)
    db_session.flush()
    db_session.add(
        OrganizationMembership(organization_id=org.id, user_id=reviewer.id, role=UserRole.INVESTIGATION_MANAGER, is_active=True)
    )
    db_session.commit()
    h_rev = _headers(client, reviewer.email, pwd, org.id)

    # Parameter tampering rejected (409)
    assert (
        client.post(
            f"/api/v1/investigations/approvals/{req.id}/review",
            headers=h_rev,
            json={"decision": "APPROVED", "expected_action_type": "OTHER_ACTION", "expected_payload": {"battery_id": bat["id"]}},
        ).status_code
        == 409
    )

    # Valid independent approval succeeds (200), replay rejected (409)
    assert (
        client.post(
            f"/api/v1/investigations/approvals/{req.id}/review",
            headers=h_rev,
            json={"decision": "APPROVED", "expected_action_type": "QUARANTINE_BATTERY", "expected_payload": {"battery_id": bat["id"]}},
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/investigations/approvals/{req.id}/review",
            headers=h_rev,
            json={"decision": "APPROVED", "expected_action_type": "QUARANTINE_BATTERY", "expected_payload": {"battery_id": bat["id"]}},
        ).status_code
        == 409
    )


class _FabricatedSourceProvider:
    model_name = "mock-hallucinator"

    def next_step(self, context: dict) -> dict:
        return {
            "action": "final",
            "findings": {
                "verified_facts": ["Fake fact"],
                "source_record_ids": [str(uuid.uuid4())],
            },
        }


class _TimeoutProvider:
    model_name = "mock-timeout"

    def next_step(self, context: dict) -> dict:
        raise TimeoutError("Provider timed out")


def test_fabricated_source_id_and_provider_timeout_rejected(client: TestClient, db_session: Session):
    org, admin, _, mem_adm, pwd = _setup_org(db_session)
    h_adm = _headers(client, admin.email, pwd, org.id)
    bat = client.post(
        "/api/v1/batteries",
        headers=h_adm,
        json={"serial_number": f"SN-{uuid.uuid4().hex[:6]}", "qr_code": f"QR-{uuid.uuid4().hex[:6]}", "battery_type": "LFP_48V"},
    ).json()
    inc_id = client.post(
        "/api/v1/incidents",
        headers=h_adm,
        json={"battery_id": bat["id"], "incident_type": "MISSING_BATTERY", "severity": "HIGH"},
    ).json()["id"]

    org_ctx = OrgContext(
        user=admin,
        session=UserSession(id=uuid.uuid4(), user_id=admin.id, refresh_token_hash="x", expires_at=admin.created_at),
        organization_id=org.id,
        membership=mem_adm,
        permissions={"investigation:run", "investigation:approve", "incident:read"},
    )

    res_fab = run_investigation(db_session, org_ctx, uuid.UUID(inc_id), provider=_FabricatedSourceProvider())
    assert res_fab["status"] == "FAILED"
    assert "fabricated" in res_fab["error"].lower()

    res_to = run_investigation(db_session, org_ctx, uuid.UUID(inc_id), provider=_TimeoutProvider())
    assert res_to["status"] == "FAILED"
    assert "timed out" in res_to["error"].lower()
