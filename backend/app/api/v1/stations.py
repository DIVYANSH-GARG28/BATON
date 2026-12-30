import uuid

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import OrgContext, require_permission
from app.models.identity import Station

router = APIRouter(prefix="/api/v1/stations", tags=["stations"])


class StationOut(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    code: str
    name: str
    city: str | None
    is_active: bool


@router.get("", response_model=list[StationOut])
def list_stations(
    search: str | None = Query(default=None),
    is_active: bool | None = Query(default=True),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    org_ctx: OrgContext = Depends(require_permission("org:read")),
    db: Session = Depends(get_db),
) -> list[StationOut]:
    stmt = select(Station).where(Station.organization_id == org_ctx.organization_id)
    if is_active is not None:
        stmt = stmt.where(Station.is_active == is_active)
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(or_(Station.name.ilike(term), Station.code.ilike(term)))
    rows = db.scalars(stmt.order_by(Station.name.asc()).limit(limit).offset(offset)).all()
    return [
        StationOut(
            id=s.id,
            organization_id=s.organization_id,
            code=s.code,
            name=s.name,
            city=s.city,
            is_active=s.is_active,
        )
        for s in rows
    ]
