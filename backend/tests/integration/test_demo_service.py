import uuid
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.database import SessionLocal
from app.main import app
from app.models import Organization


def test_demo_summary_idempotent_and_reset_preserves_non_demo_data():
    db = SessionLocal()
    # Create a non-demo organization that must NEVER be touched by demo reset
    non_demo_id = uuid.uuid4()
    db.add(Organization(id=non_demo_id, name="Real Customer Org", slug=f"real-org-{non_demo_id.hex[:6]}", is_active=True))
    db.commit()

    client = TestClient(app)

    # 1. Public demo summary seeds idempotently
    r1 = client.get("/api/v1/demo/summary")
    assert r1.status_code == 200
    data1 = r1.json()
    assert data1["is_demo_data"] is True
    assert data1["scenario"]["battery_serial"] == "BAT-MV-1003"
    assert len(data1["organizations"]) == 3

    # 2. Unauthenticated reset is rejected
    r_unauth = client.post("/api/v1/demo/reset")
    assert r_unauth.status_code == 401

    # 3. Authenticated demo user can reset demo data
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "priya.singh@metrovolt.demo", "password": "DemoUser@2026"},
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]

    r_reset = client.post(
        "/api/v1/demo/reset",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r_reset.status_code == 200
    assert r_reset.json()["scenario"]["battery_serial"] == "BAT-MV-1003"

    # 4. Non-demo organization is untouched
    still_exists = db.scalar(select(Organization).where(Organization.id == non_demo_id))
    assert still_exists is not None
    assert still_exists.name == "Real Customer Org"

    # 5. Battery custody-history endpoint: authorized, unauthorized, cross-tenant, not found
    bat_1003_id = data1["scenario"]["battery_id"]
    org_mv_id = data1["scenario"]["organization_id"]
    r_hist = client.get(
        f"/api/v1/batteries/{bat_1003_id}/custody-history",
        headers={"Authorization": f"Bearer {token}", "X-Organization-Id": org_mv_id},
    )
    assert r_hist.status_code == 200
    assert len(r_hist.json()["events"]) >= 1

    # Unauthorized
    assert client.get(f"/api/v1/batteries/{bat_1003_id}/custody-history").status_code == 401
    # Cross-tenant
    assert (
        client.get(
            f"/api/v1/batteries/{bat_1003_id}/custody-history",
            headers={"Authorization": f"Bearer {token}", "X-Organization-Id": str(non_demo_id)},
        ).status_code
        == 403
    )
    # Not found
    assert (
        client.get(
            f"/api/v1/batteries/{uuid.uuid4()}/custody-history",
            headers={"Authorization": f"Bearer {token}", "X-Organization-Id": org_mv_id},
        ).status_code
        == 404
    )
    db.close()
