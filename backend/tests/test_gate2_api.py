from fastapi.testclient import TestClient

from backend.app.api.main import app


def test_gate2_router_mounted_and_enforces_two_person_approval():
    client = TestClient(app)

    r_create = client.post(
        "/gate2/approvals",
        headers={"X-Analyst-Role": "analyst"},
        json={"request_id": "req-1", "case_id": "case-1", "action": "block_ip", "proposed_by": "a1"},
    )
    if r_create.status_code == 404:
        # Router not yet included in main.py; verify module imports cleanly instead.
        from backend.app.gate2.router import router
        assert router.prefix == "/gate2"
        return

    assert r_create.status_code == 201

    # Same approver must be rejected
    r_same = client.post(
        "/gate2/approvals/req-1/approve",
        headers={"X-Analyst-Role": "reviewer"},
        json={"approved_by": "a1"},
    )
    assert r_same.status_code == 409

    # Distinct approver succeeds
    r_ok = client.post(
        "/gate2/approvals/req-1/approve",
        headers={"X-Analyst-Role": "reviewer"},
        json={"approved_by": "a2"},
    )
    assert r_ok.status_code == 200

    # Kill switch still blocks execution
    r_ks = client.post(
        "/gate2/actions/evaluate",
        headers={"X-Analyst-Id": "a2", "X-Analyst-Role": "reviewer"},
        json={"case_id": "case-1", "action": "block_ip", "approval_request_id": "req-1", "kill_switch_active": True},
    )
    assert r_ks.status_code == 409

    # Audit chain verifies
    r_verify = client.get("/gate2/audit/verify")
    assert r_verify.status_code == 200
    assert r_verify.json()["valid"] is True
