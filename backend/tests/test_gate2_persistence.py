from backend.app.gate2.governance import ApprovalRequest
from backend.app.gate2.store import Gate2SQLiteStore


def test_gate2_sqlite_persistence_and_audit_chain(tmp_path):
    db_url = f"sqlite:///{tmp_path / 'gate2_test.db'}"
    store1 = Gate2SQLiteStore(db_url)
    store1.create_approval(ApprovalRequest("req-p1", "case-p1", "freeze_account", "a1"))
    store1.approve_request("req-p1", "a2")
    store1.append_kill_switch("admin-1", "admin", True, "maintenance")
    store1.append_audit({"case_id": "case-p1", "action": "freeze_account", "decision": "ALLOWED"})

    store2 = Gate2SQLiteStore(db_url)
    loaded = store2.get_approval("req-p1")
    assert loaded is not None
    assert loaded.status == "approved"
    assert loaded.approved_by == "a2"
    assert len(store2.list_kill_switch_history()) == 1
    assert store2.verify_audit()["valid"] is True
