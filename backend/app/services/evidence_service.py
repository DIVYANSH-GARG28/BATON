import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.storage import storage_adapter
from app.core.permissions import OrgContext
from app.models.incidents import EvidenceFile, EvidenceReference
from app.models.reliability import AuditLog
from app.schemas.incidents import EvidenceOut

MAX_EVIDENCE_BYTES = 10 * 1024 * 1024  # 10 MB
ALLOWED_CONTENT_TYPES = {
    "text/plain",
    "image/jpeg",
    "image/png",
    "application/pdf",
    "application/octet-stream",
}


def _to_evidence_out(ef: EvidenceFile) -> EvidenceOut:
    return EvidenceOut(
        id=ef.id,
        organization_id=ef.organization_id,
        uploaded_by=ef.uploaded_by,
        storage_key=ef.storage_key,
        file_name=ef.file_name,
        content_type=ef.content_type,
        size_bytes=ef.size_bytes,
        checksum_sha256=ef.checksum_sha256,
        created_at=ef.created_at,
    )


def upload_evidence(
    db: Session,
    org_ctx: OrgContext,
    file_name: str,
    content_type: str,
    data: bytes,
    entity_type: str | None = None,
    entity_id: uuid.UUID | None = None,
) -> EvidenceOut:
    if len(data) > MAX_EVIDENCE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="Evidence file exceeds maximum allowed size",
        )
    if content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported content type: {content_type}",
        )
    storage_key, checksum = storage_adapter.put_object(org_ctx.organization_id, file_name, data)
    ef = EvidenceFile(
        organization_id=org_ctx.organization_id,
        uploaded_by=org_ctx.user.id,
        storage_key=storage_key,
        file_name=file_name,
        content_type=content_type,
        size_bytes=len(data),
        checksum_sha256=checksum,
    )
    db.add(ef)
    db.flush()

    if entity_type and entity_id:
        db.add(
            EvidenceReference(
                organization_id=org_ctx.organization_id,
                evidence_file_id=ef.id,
                entity_type=entity_type,
                entity_id=entity_id,
            )
        )

    db.add(
        AuditLog(
            organization_id=org_ctx.organization_id,
            actor_user_id=org_ctx.user.id,
            action="EVIDENCE_UPLOADED",
            entity_type="EVIDENCE_FILE",
            entity_id=ef.id,
            after_state={"checksum_sha256": checksum, "size_bytes": len(data)},
        )
    )
    db.commit()
    db.refresh(ef)
    return _to_evidence_out(ef)


def list_evidence(
    db: Session,
    org_ctx: OrgContext,
    incident_id: uuid.UUID | None = None,
    handover_id: uuid.UUID | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[EvidenceOut]:
    stmt = select(EvidenceFile).where(EvidenceFile.organization_id == org_ctx.organization_id)
    if incident_id is not None:
        stmt = stmt.join(
            EvidenceReference,
            (EvidenceReference.evidence_file_id == EvidenceFile.id)
            & (EvidenceReference.organization_id == org_ctx.organization_id),
        ).where(
            EvidenceReference.entity_type == "INCIDENT",
            EvidenceReference.entity_id == incident_id,
        )
    elif handover_id is not None:
        stmt = stmt.join(
            EvidenceReference,
            (EvidenceReference.evidence_file_id == EvidenceFile.id)
            & (EvidenceReference.organization_id == org_ctx.organization_id),
        ).where(
            EvidenceReference.entity_type == "HANDOVER",
            EvidenceReference.entity_id == handover_id,
        )
    rows = db.scalars(stmt.order_by(EvidenceFile.created_at.desc()).limit(limit).offset(offset)).all()
    return [_to_evidence_out(ef) for ef in rows]


def get_evidence(db: Session, org_ctx: OrgContext, evidence_id: uuid.UUID) -> EvidenceOut:
    ef = db.scalar(
        select(EvidenceFile).where(
            EvidenceFile.id == evidence_id,
            EvidenceFile.organization_id == org_ctx.organization_id,
        )
    )
    if ef is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence not found")
    return _to_evidence_out(ef)


def list_evidence(
    db: Session,
    org_ctx: OrgContext,
    incident_id: uuid.UUID | None = None,
    handover_id: uuid.UUID | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[EvidenceOut]:
    stmt = select(EvidenceFile).where(EvidenceFile.organization_id == org_ctx.organization_id)
    if incident_id is not None:
        stmt = stmt.join(
            EvidenceReference,
            (EvidenceReference.evidence_file_id == EvidenceFile.id)
            & (EvidenceReference.organization_id == org_ctx.organization_id),
        ).where(
            EvidenceReference.entity_type == "INCIDENT",
            EvidenceReference.entity_id == incident_id,
        )
    elif handover_id is not None:
        stmt = stmt.join(
            EvidenceReference,
            (EvidenceReference.evidence_file_id == EvidenceFile.id)
            & (EvidenceReference.organization_id == org_ctx.organization_id),
        ).where(
            EvidenceReference.entity_type == "HANDOVER",
            EvidenceReference.entity_id == handover_id,
        )
    rows = db.scalars(stmt.order_by(EvidenceFile.created_at.desc()).limit(limit).offset(offset)).all()
    return [_to_evidence_out(ef) for ef in rows]
