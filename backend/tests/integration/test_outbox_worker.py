import uuid

import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Organization, OutboxEvent
from app.models.enums import OutboxStatus
from app.workers.outbox_worker import process_pending_outbox_events


def _pg_available() -> bool:
    try:
        engine = create_engine(settings.database_url, pool_pre_ping=True)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not _pg_available(), reason="PostgreSQL unavailable")


def test_outbox_worker_processes_pending_events():
    engine = create_engine(settings.database_url, pool_pre_ping=True)
    with Session(engine) as db:
        org = Organization(name="Outbox Org", slug=f"ob-{uuid.uuid4().hex[:8]}")
        db.add(org)
        db.flush()
        ev = OutboxEvent(
            organization_id=org.id,
            event_type="battery.custody.transitioned",
            payload_json={"battery_id": str(uuid.uuid4())},
            status=OutboxStatus.PENDING,
        )
        db.add(ev)
        db.commit()

        count = process_pending_outbox_events(db, limit=1000)
        assert count >= 1

        refreshed = db.scalar(select(OutboxEvent).where(OutboxEvent.id == ev.id))
        assert refreshed is not None
        assert refreshed.status == OutboxStatus.PROCESSED
        assert refreshed.processed_at is not None
