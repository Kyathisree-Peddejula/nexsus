from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from backend.app.gate2.contracts import compute_audit_hash

HIGH_IMPACT_ACTIONS = {"block_ip", "freeze_account"}
ROLE_PERMISSIONS: dict[str, set[str]] = {
    "analyst": {"read", "run_investigator", "propose_action"},
    "reviewer": {"read", "run_investigator", "propose_action", "approve_action", "review_case"},
    "admin": {"read", "run_investigator", "propose_action", "approve_action", "review_case", "toggle_kill_switch"},
}


@dataclass
class ApprovalRequest:
    request_id: str
    case_id: str
    action: str
    proposed_by: str
    status: str = "pending"
    approved_by: str | None = None


def can_perform(role: str, permission: str) -> bool:
    return permission in ROLE_PERMISSIONS.get(role.lower(), set())


def evaluate_action_gate(
    *,
    action: str,
    actor_id: str,
    role: str,
    kill_switch_active: bool,
    approval: ApprovalRequest | None = None,
) -> tuple[bool, str]:
    if kill_switch_active:
        return False, "BLOCKED: backend kill switch is active"
    if not can_perform(role, "propose_action"):
        return False, f"BLOCKED: role '{role}' cannot propose actions"
    if action in HIGH_IMPACT_ACTIONS:
        if approval is None or approval.status != "approved" or not approval.approved_by:
            return False, "BLOCKED: two-person approval required for high-impact action"
        if approval.approved_by == approval.proposed_by:
            return False, "BLOCKED: distinct second approver required"
    return True, "ALLOWED"


def verify_audit_chain(entries: list[dict[str, Any]]) -> dict[str, Any]:
    prev_hash = "GENESIS"
    for idx, entry in enumerate(entries):
        stored_prev = entry.get("prev_hash", "")
        stored_hash = entry.get("entry_hash", "")
        payload = {k: v for k, v in entry.items() if k not in {"prev_hash", "entry_hash"}}
        expected = compute_audit_hash(prev_hash, payload)
        if stored_prev != prev_hash or stored_hash != expected:
            return {"valid": False, "broken_at_index": idx, "count": len(entries)}
        prev_hash = stored_hash
    return {"valid": True, "broken_at_index": None, "count": len(entries)}
