import hashlib
import json
import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.llm_provider import LLMProvider
from app.core.config import settings
from app.core.permissions import OrgContext
from app.models.ai_ops import AgentRun, AgentToolCall, ApprovalRequest
from app.models.enums import AgentRunStatus, ApprovalStatus, ToolCallStatus
from app.models.incidents import Incident
from app.models.reliability import AuditLog
from app.services.investigation_tools import TOOL_REGISTRY


class InvestigationFindingsSchema(BaseModel):
    verified_facts: list[str] = Field(default_factory=list)
    participant_claims: list[str] = Field(default_factory=list)
    available_evidence: list[str] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)
    inferences: list[str] = Field(default_factory=list)
    recommended_next_steps: list[str] = Field(default_factory=list)
    source_record_ids: list[str] = Field(default_factory=list)


def run_investigation(
    db: Session,
    org_ctx: OrgContext,
    incident_id: uuid.UUID,
    provider: LLMProvider | None = None,
    max_tool_calls: int = 8,
) -> dict:
    inc = db.scalar(
        select(Incident).where(
            Incident.id == incident_id,
            Incident.organization_id == org_ctx.organization_id,
        )
    )
    if inc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")

    run = AgentRun(
        organization_id=org_ctx.organization_id,
        incident_id=inc.id,
        triggered_by=org_ctx.user.id,
        status=AgentRunStatus.RUNNING,
    )
    db.add(run)
    db.flush()

    if provider is None and not settings.llm_api_key:
        run.status = AgentRunStatus.AI_UNAVAILABLE
        run.error_message = "LLM_API_KEY is not configured"
        run.completed_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(run)
        return {"run_id": str(run.id), "status": run.status.value, "error": run.error_message}

    if provider is None:
        run.status = AgentRunStatus.AI_UNAVAILABLE
        run.error_message = "No active LLM provider adapter configured"
        run.completed_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(run)
        return {"run_id": str(run.id), "status": run.status.value, "error": run.error_message}

    history: list[dict] = []
    observed_ids: set[str] = {str(inc.id), str(inc.battery_id)}
    for _ in range(max_tool_calls):
        try:
            step = provider.next_step(
                {
                    "incident_id": str(inc.id),
                    "organization_id": str(org_ctx.organization_id),
                    "history": history,
                }
            )
        except Exception as exc:
            run.status = AgentRunStatus.FAILED
            run.error_message = f"Provider error: {exc}"
            run.completed_at = datetime.now(timezone.utc)
            db.commit()
            return {"run_id": str(run.id), "status": run.status.value, "error": run.error_message}

        action = step.get("action")
        if action == "tool_call":
            tool_name = str(step.get("tool_name", ""))
            tool_input = dict(step.get("tool_input", {}))
            fn = TOOL_REGISTRY.get(tool_name)
            if fn is None:
                db.add(
                    AgentToolCall(
                        agent_run_id=run.id,
                        tool_name=tool_name,
                        tool_input=tool_input,
                        status=ToolCallStatus.DENIED,
                        error_message="Unknown or unauthorised tool",
                    )
                )
                history.append({"tool": tool_name, "error": "Unknown tool"})
                continue

            try:
                if tool_name == "request_human_approval":
                    tool_input["agent_run_id"] = str(run.id)
                output = fn(db, org_ctx, tool_input)
                db.add(
                    AgentToolCall(
                        agent_run_id=run.id,
                        tool_name=tool_name,
                        tool_input=tool_input,
                        tool_output=output,
                        status=ToolCallStatus.SUCCESS,
                    )
                )
                for v in output.values():
                    if isinstance(v, str):
                        observed_ids.add(v)
                history.append({"tool": tool_name, "output": output})
            except Exception as exc:
                db.add(
                    AgentToolCall(
                        agent_run_id=run.id,
                        tool_name=tool_name,
                        tool_input=tool_input,
                        status=ToolCallStatus.ERROR,
                        error_message=str(exc),
                    )
                )
                history.append({"tool": tool_name, "error": str(exc)})
        elif action == "final":
            try:
                findings = InvestigationFindingsSchema.model_validate(step.get("findings", {}))
            except ValidationError as exc:
                run.status = AgentRunStatus.FAILED
                run.error_message = f"Malformed findings schema: {exc}"
                run.completed_at = datetime.now(timezone.utc)
                db.commit()
                return {"run_id": str(run.id), "status": run.status.value, "error": run.error_message}

            unverified = [sid for sid in findings.source_record_ids if sid not in observed_ids]
            if unverified:
                run.status = AgentRunStatus.FAILED
                run.error_message = f"Unverified or fabricated source_record_ids: {unverified}"
                run.completed_at = datetime.now(timezone.utc)
                db.commit()
                return {"run_id": str(run.id), "status": run.status.value, "error": run.error_message}

            run.status = AgentRunStatus.COMPLETED
            run.findings_json = findings.model_dump()
            run.completed_at = datetime.now(timezone.utc)
            db.add(
                AuditLog(
                    organization_id=org_ctx.organization_id,
                    actor_user_id=org_ctx.user.id,
                    action="AI_INVESTIGATION_COMPLETED",
                    entity_type="AGENT_RUN",
                    entity_id=run.id,
                    after_state={"incident_id": str(inc.id)},
                )
            )
            db.commit()
            db.refresh(run)
            return {
                "run_id": str(run.id),
                "status": run.status.value,
                "findings": run.findings_json,
            }
        else:
            run.status = AgentRunStatus.FAILED
            run.error_message = f"Invalid provider action: {action}"
            run.completed_at = datetime.now(timezone.utc)
            db.commit()
            return {"run_id": str(run.id), "status": run.status.value, "error": run.error_message}

    run.status = AgentRunStatus.FAILED
    run.error_message = "Tool budget exhausted"
    run.completed_at = datetime.now(timezone.utc)
    db.commit()
    return {"run_id": str(run.id), "status": run.status.value, "error": run.error_message}


def get_run(db: Session, org_ctx: OrgContext, run_id: uuid.UUID) -> dict:
    run = db.scalar(
        select(AgentRun).where(
            AgentRun.id == run_id,
            AgentRun.organization_id == org_ctx.organization_id,
        )
    )
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent run not found")
    calls = db.scalars(select(AgentToolCall).where(AgentToolCall.agent_run_id == run.id)).all()
    return {
        "id": str(run.id),
        "incident_id": str(run.incident_id),
        "status": run.status.value,
        "findings": run.findings_json,
        "error": run.error_message,
        "tool_calls": [
            {"tool_name": c.tool_name, "status": c.status.value, "tool_input": c.tool_input}
            for c in calls
        ],
    }


def review_approval(
    db: Session,
    org_ctx: OrgContext,
    approval_id: uuid.UUID,
    decision: ApprovalStatus,
    expected_action_type: str,
    expected_payload: dict,
) -> dict:
    req = db.scalar(
        select(ApprovalRequest)
        .where(
            ApprovalRequest.id == approval_id,
            ApprovalRequest.organization_id == org_ctx.organization_id,
        )
        .with_for_update()
    )
    if req is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approval request not found")
    if req.agent_run_id is not None:
        run = db.scalar(select(AgentRun).where(AgentRun.id == req.agent_run_id))
        if run is not None and run.triggered_by == org_ctx.user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Requester cannot review their own investigation approval request",
            )
    if req.status != ApprovalStatus.PENDING:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Approval already reviewed")
    if req.action_type != expected_action_type or req.payload_json != expected_payload:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Approval parameters do not match proposed action",
        )

    req.status = decision
    req.reviewed_by = org_ctx.user.id
    req.reviewed_at = datetime.now(timezone.utc)
    db.add(
        AuditLog(
            organization_id=org_ctx.organization_id,
            actor_user_id=org_ctx.user.id,
            action="APPROVAL_REQUEST_REVIEWED",
            entity_type="APPROVAL_REQUEST",
            entity_id=req.id,
            after_state={"decision": decision.value, "action_type": req.action_type},
        )
    )
    db.commit()
    db.refresh(req)
    return {"id": str(req.id), "status": req.status.value}


def list_approvals(db: Session, org_ctx: OrgContext) -> list[dict]:
    rows = db.scalars(
        select(ApprovalRequest)
        .where(ApprovalRequest.organization_id == org_ctx.organization_id)
        .order_by(ApprovalRequest.created_at.desc())
    ).all()
    return [
        {
            "id": str(r.id),
            "incident_id": str(r.incident_id) if r.incident_id else None,
            "action_type": r.action_type,
            "payload_json": r.payload_json,
            "status": r.status.value,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]
