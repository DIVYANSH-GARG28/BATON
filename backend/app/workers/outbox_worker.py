from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.enums import OutboxStatus
from app.models.reliability import OutboxEvent


def process_pending_outbox_events(db: Session, limit: int = 50, max_attempts: int = 5) -> int:
    events = db.scalars(
        select(OutboxEvent)
        .where(OutboxEvent.status == OutboxStatus.PENDING)
        .order_by(OutboxEvent.created_at.asc())
        .limit(limit)
        .with_for_update(skip_locked=True)
    ).all()

    processed = 0
    for ev in events:
        try:
            ev.status = OutboxStatus.PROCESSED
            ev.processed_at = datetime.now(timezone.utc)
            processed += 1
        except Exception as exc:
            ev.attempts += 1
            ev.last_error = str(exc)
            if ev.attempts >= max_attempts:
                ev.status = OutboxStatus.FAILED
    db.commit()
    return processed
