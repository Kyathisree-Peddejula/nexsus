from backend.app.gate2.contracts import compute_audit_hash, validate_evidence_refs
from backend.app.gate2.governance import ApprovalRequest, evaluate_action_gate, verify_audit_chain


def test_evidence_validation():
    result = validate_evidence_refs(["inc-1", "inc-999"], {"inc-1", "inc-2"})
    assert result["verified"] == ["inc-1"]
    assert result["unverified"] == ["inc-999"]


def test_two_person_approval_and_kill_switch():
    blocked_ks, _ = evaluate_action_gate(
        action="block_ip",
        actor_id="analyst-2",
        role="reviewer",
        kill_switch_active=True,
        approval=ApprovalRequest("r1", "c1", "block_ip", "analyst-1", "approved", "analyst-2"),
    )
    assert blocked_ks is False

    same_approver, _ = evaluate_action_gate(
        action="block_ip",
        actor_id="analyst-1",
        role="reviewer",
        kill_switch_active=False,
        approval=ApprovalRequest("r1", "c1", "block_ip", "analyst-1", "approved", "analyst-1"),
    )
    assert same_approver is False

    allowed, _ = evaluate_action_gate(
        action="block_ip",
        actor_id="analyst-2",
        role="reviewer",
        kill_switch_active=False,
        approval=ApprovalRequest("r1", "c1", "block_ip", "analyst-1", "approved", "analyst-2"),
    )
    assert allowed is True


def test_audit_hash_chain_detects_tamper():
    payload = {"case_id": "c1", "action": "add_case_note", "decision": "ALLOWED"}
    h1 = compute_audit_hash("GENESIS", payload)
    entries = [{"case_id": "c1", "action": "add_case_note", "decision": "ALLOWED", "prev_hash": "GENESIS", "entry_hash": h1}]
    assert verify_audit_chain(entries)["valid"] is True

    entries[0]["decision"] = "BLOCKED"
    assert verify_audit_chain(entries)["valid"] is False
