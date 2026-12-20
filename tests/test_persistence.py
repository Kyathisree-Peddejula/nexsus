from datetime import datetime, timezone
from pathlib import Path

from backend.app.db.repository import NEXSUSRepository
from backend.app.schemas.event import EntityRef, SharedEvent


def test_records_survive_new_repository_instance(tmp_path: Path):
    db_url = f"sqlite:///{(tmp_path / 'test_nexsus.db').as_posix()}"
    repo1 = NEXSUSRepository(database_url=db_url)

    t0 = datetime(2026, 12, 5, 14, 0, tzinfo=timezone.utc)
    repo1.upsert_incident(
        SharedEvent(
            event_id="inc-p1",
            domain="fraud",
            event_type="suspicious_transfer",
            event_time=t0,
            entity_refs=[EntityRef(entity_type="device", canonical_value="DEV-P1", is_synthetic=True)],
            model_name="fingraph-lgb",
            model_version="v1",
            score=0.95,
            risk_level="high",
            evidence_refs=["tx-p1"],
            dataset_id="persist-test",
        )
    )
    repo1.upsert_incident(
        SharedEvent(
            event_id="inc-p2",
            domain="network",
            event_type="flow_spike",
            event_time=t0,
            entity_refs=[EntityRef(entity_type="device", canonical_value="DEV-P1", is_synthetic=True)],
            model_name="sentinel-ae",
            model_version="v1",
            score=0.89,
            risk_level="high",
            evidence_refs=["fl-p2"],
            dataset_id="persist-test",
        )
    )
    cases = repo1.recompute_cases(window_minutes=30)
    assert len(cases) == 1
    cid = cases[0]["case_id"]

    report = repo1.investigate_case(cid)
    assert report is not None
    assert report["case_id"] == cid

    rev = repo1.record_review(cid, analyst_id="analyst-9", verdict="escalated", notes="Persisted check")
    assert rev is not None

    audit = repo1.record_sandbox_action(
        case_id=cid,
        action_type="add_case_note",
        analyst_id="analyst-9",
        analyst_approved=True,
        payload={"note": "Persisted note"},
    )
    assert audit is not None
    assert audit["verified_result"] is True

    # Simulate app restart with a fresh repository pointing to the same database file.
    repo2 = NEXSUSRepository(database_url=db_url)
    assert len(repo2.list_incidents()) == 2
    persisted_case = repo2.get_case(cid)
    assert persisted_case is not None
    assert persisted_case["status"] == "escalated"
    assert persisted_case["latest_report"] is not None
    assert len(repo2.list_audit_logs()) == 1
