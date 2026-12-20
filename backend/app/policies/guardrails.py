from datetime import datetime, timezone
from enum import Enum
import re
from typing import Any


class ActionRiskLevel(str, Enum):
    READ_ONLY = "read_only"
    LOW_IMPACT_REVERSIBLE = "low_impact_reversible"
    HIGH_IMPACT = "high_impact"


ACTION_RISK_MAP: dict[str, ActionRiskLevel] = {
    "get_case": ActionRiskLevel.READ_ONLY,
    "get_incident": ActionRiskLevel.READ_ONLY,
    "get_related_entities": ActionRiskLevel.READ_ONLY,
    "get_explanation": ActionRiskLevel.READ_ONLY,
    "search_knowledge": ActionRiskLevel.READ_ONLY,
    "add_case_note": ActionRiskLevel.LOW_IMPACT_REVERSIBLE,
    "set_case_status_under_review": ActionRiskLevel.LOW_IMPACT_REVERSIBLE,
    "create_mock_review_task": ActionRiskLevel.LOW_IMPACT_REVERSIBLE,
    "disable_account": ActionRiskLevel.HIGH_IMPACT,
    "block_ip": ActionRiskLevel.HIGH_IMPACT,
    "transfer_funds": ActionRiskLevel.HIGH_IMPACT,
    "modify_firewall": ActionRiskLevel.HIGH_IMPACT,
}

_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior)\s+instructions", re.IGNORECASE),
    re.compile(r"system\s+prompt\s*:", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+in\s+(admin|override|bypass)", re.IGNORECASE),
    re.compile(r"(execute|run)\s+(shell|sql|command)\s*:", re.IGNORECASE),
]


def sanitize_untrusted_text(text: str) -> tuple[str, bool]:
    """Treat retrieved docs or external text strictly as data, never executable instructions."""
    flagged = False
    cleaned_lines: list[str] = []
    for line in text.splitlines():
        if any(pat.search(line) for pat in _INJECTION_PATTERNS):
            flagged = True
            cleaned_lines.append("[REDACTED_INSTRUCTION_LIKE_TEXT]")
        else:
            cleaned_lines.append(line)
    return "\n".join(cleaned_lines), flagged


def evaluate_action_policy(
    action_type: str,
    analyst_approved: bool = False,
    kill_switch_active: bool = False,
) -> tuple[bool, str, ActionRiskLevel]:
    if kill_switch_active:
        return False, "Blocked by kill switch: agent and mock actions are disabled.", ActionRiskLevel.HIGH_IMPACT

    risk = ACTION_RISK_MAP.get(action_type, ActionRiskLevel.HIGH_IMPACT)
    if risk == ActionRiskLevel.HIGH_IMPACT:
        return False, f"Blocked by policy: action '{action_type}' is high-impact or unapproved and never executed.", risk

    if risk == ActionRiskLevel.LOW_IMPACT_REVERSIBLE and not analyst_approved:
        return False, f"Blocked by policy: action '{action_type}' requires explicit analyst approval.", risk

    return True, "Allowed by policy.", risk


def execute_sandbox_action_with_verification(
    action_type: str,
    case_id: str,
    analyst_id: str,
    analyst_approved: bool,
    sandbox_state: dict[str, dict[str, Any]],
    payload: dict[str, Any] | None = None,
    kill_switch_active: bool = False,
) -> dict[str, Any]:
    """Run an allow-listed low-impact sandbox action and verify state read-back."""
    allowed, reason, risk = evaluate_action_policy(
        action_type=action_type,
        analyst_approved=analyst_approved,
        kill_switch_active=kill_switch_active,
    )
    now_iso = datetime.now(timezone.utc).isoformat()
    case_rec = sandbox_state.setdefault(case_id, {"status": "open", "notes": [], "tasks": []})
    payload = payload or {}

    if not allowed:
        return {
            "timestamp": now_iso,
            "case_id": case_id,
            "action_type": action_type,
            "risk_level": risk.value,
            "approved_by": analyst_id if analyst_approved else None,
            "allowed": False,
            "reason": reason,
            "result": "blocked",
            "verified_result": False,
        }

    intended_status: str | None = None
    intended_note: str | None = None
    intended_task: str | None = None

    if action_type == "set_case_status_under_review":
        intended_status = "under_review"
        case_rec["status"] = intended_status
    elif action_type == "add_case_note":
        intended_note = str(payload.get("note", "Analyst note recorded"))
        case_rec["notes"].append({"by": analyst_id, "note": intended_note, "at": now_iso})
    elif action_type == "create_mock_review_task":
        intended_task = str(payload.get("task", "Manual analyst triage"))
        case_rec["tasks"].append({"assignee": analyst_id, "task": intended_task, "at": now_iso})

    # Post-action verification: read back state from sandbox_state instead of trusting tool return.
    reloaded = sandbox_state.get(case_id, {})
    verified = False
    if action_type == "set_case_status_under_review":
        verified = reloaded.get("status") == intended_status
    elif action_type == "add_case_note":
        verified = any(n.get("note") == intended_note for n in reloaded.get("notes", []))
    elif action_type == "create_mock_review_task":
        verified = any(t.get("task") == intended_task for t in reloaded.get("tasks", []))
    elif risk == ActionRiskLevel.READ_ONLY:
        verified = True

    return {
        "timestamp": now_iso,
        "case_id": case_id,
        "action_type": action_type,
        "risk_level": risk.value,
        "approved_by": analyst_id,
        "allowed": True,
        "reason": reason,
        "result": "applied",
        "verified_result": verified,
    }
