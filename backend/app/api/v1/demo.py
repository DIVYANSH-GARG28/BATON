from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import AuthContext, get_current_auth
from app.services.demo_service import reset_demo_data, seed_demo_data

router = APIRouter(prefix="/api/v1/demo", tags=["demo"])


@router.get("/summary")
def demo_summary(db: Session = Depends(get_db)) -> dict:
    """Return the synthetic demo dataset summary, seeding idempotently if needed."""
    return seed_demo_data(db)


@router.post("/reset")
def demo_reset(
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> dict:
    """Safely reset ONLY demo-owned records and re-seed the synthetic dataset."""
    return reset_demo_data(db, actor_user_id=auth.user.id)
