from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import OrgContext, require_permission
from app.schemas.incidents import ReconciliationCreateRequest, ReconciliationOut
from app.services import reconciliation_service

router = APIRouter(prefix="/api/v1/reconciliations", tags=["reconciliations"])


@router.post("", response_model=ReconciliationOut, status_code=status.HTTP_201_CREATED)
def submit_reconciliation(
    payload: ReconciliationCreateRequest,
    org_ctx: OrgContext = Depends(require_permission("reconciliation:write")),
    db: Session = Depends(get_db),
) -> ReconciliationOut:
    return reconciliation_service.submit_reconciliation(db, org_ctx, payload)
