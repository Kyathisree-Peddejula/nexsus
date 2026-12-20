from __future__ import annotations

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel

from backend.app.gate2.contracts import load_model_metrics, validate_evidence_refs
from backend.app.gate2.correlation import correlate_incidents
from backend.app.gate2.governance import ApprovalRequest, can_perform, evaluate_action_gate
from backend.app.gate2.store import Gate2SQLiteStore

router = APIRouter(prefix="/gate2", tags=["gate2"])
_store = Gate2SQLiteStore()


class ApprovalCreateRequest(BaseModel):
    request_id: str
    case_id: str
    action: str
    proposed_by: str


class ApprovalDecisionRequest(BaseModel):
    approved_by: str


class ActionGateRequest(BaseModel):
    case_id: str
    action: str
    approval_request_id: str | None = None
    kill_switch_active: bool = False


class EvidenceCheckRequest(BaseModel):
    evidence_refs: list[str]
    known_incident_ids: list[str]


class CorrelationRequest(BaseModel):
    incidents: list[dict[str, object]]
    synthetic_links: list[dict[str, object]] | None = None


class KillSwitchToggleRequest(BaseModel):
    enabled: bool
    reason: str = ""


@router.post("/approvals", status_code=201)
def create_approval(
    req: ApprovalCreateRequest,
    x_analyst_role: str = Header(default="analyst"),
) -> dict[str, object]:
    if not can_perform(x_analyst_role, "propose_action"):
        raise HTTPException(status_code=403, detail="Role cannot propose actions")
    item = ApprovalRequest(
        request_id=req.request_id,
        case_id=req.case_id,
        action=req.action,
        proposed_by=req.proposed_by,
        status="pending",
    )
    return _store.create_approval(item)


@router.post("/approvals/{request_id}/approve")
def approve_request(
    request_id: str,
    req: ApprovalDecisionRequest,
    x_analyst_role: str = Header(default="reviewer"),
) -> dict[str, object]:
    if not can_perform(x_analyst_role, "approve_action"):
        raise HTTPException(status_code=403, detail="Role cannot approve actions")
    item = _store.get_approval(request_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Approval request not found")
    if req.approved_by == item.proposed_by:
        raise HTTPException(status_code=409, detail="Distinct second approver required")
    updated = _store.approve_request(request_id, req.approved_by)
    return updated.__dict__  # type: ignore[union-attr]


@router.post("/actions/evaluate")
def evaluate_action(
    req: ActionGateRequest,
    x_analyst_id: str = Header(default="analyst-unknown"),
    x_analyst_role: str = Header(default="analyst"),
) -> dict[str, object]:
    approval = _store.get_approval(req.approval_request_id) if req.approval_request_id else None
    allowed, reason = evaluate_action_gate(
        action=req.action,
        actor_id=x_analyst_id,
        role=x_analyst_role,
        kill_switch_active=req.kill_switch_active,
        approval=approval,
    )
    audit = _store.append_audit(
        {
            "case_id": req.case_id,
            "action": req.action,
            "actor_id": x_analyst_id,
            "role": x_analyst_role,
            "decision": "ALLOWED" if allowed else "BLOCKED",
            "reason": reason,
        }
    )
    if not allowed:
        raise HTTPException(status_code=409, detail={"reason": reason, "audit": audit})
    return {"allowed": True, "reason": reason, "audit": audit}


@router.post("/kill-switch")
def record_kill_switch(
    req: KillSwitchToggleRequest,
    x_analyst_id: str = Header(default="admin-unknown"),
    x_analyst_role: str = Header(default="admin"),
) -> dict[str, object]:
    if not can_perform(x_analyst_role, "toggle_kill_switch"):
        raise HTTPException(status_code=403, detail="Only admin can toggle kill switch")
    event = _store.append_kill_switch(x_analyst_id, x_analyst_role, req.enabled, req.reason)
    _store.append_audit({"case_id": "SYSTEM", "action": "kill_switch", **event, "decision": "RECORDED"})
    return event


@router.get("/kill-switch/history")
def kill_switch_history() -> list[dict[str, object]]:
    return _store.list_kill_switch_history()


@router.post("/evidence/validate")
def validate_evidence(req: EvidenceCheckRequest) -> dict[str, list[str]]:
    return validate_evidence_refs(req.evidence_refs, set(req.known_incident_ids))


@router.post("/correlate")
def correlate(req: CorrelationRequest) -> dict[str, object]:
    return correlate_incidents(req.incidents, synthetic_links=req.synthetic_links)


@router.get("/models/metrics")
def gate2_models_metrics() -> dict[str, object]:
    return load_model_metrics()


@router.get("/audit/verify")
def verify_audit() -> dict[str, object]:
    return _store.verify_audit()
