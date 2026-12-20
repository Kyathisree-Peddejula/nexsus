from fastapi.testclient import TestClient

from backend.app.api.main import app, store

client = TestClient(app)


def test_health_and_seeded_cases():
    store.ensure_seeded_demo_data()
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"

    cases_resp = client.get("/cases")
    assert cases_resp.status_code == 200
    cases = cases_resp.json()
    assert len(cases) >= 1
    assert cases[0]["case_id"] == "case-0001"


def test_incident_ingestion_correlation_investigation_review_and_actions():
    store.clear_all()

    ev1 = {
        "event_id": "inc-9001",
        "domain": "fraud",
        "event_type": "suspicious_transfer",
        "event_time": "2026-12-05T12:00:00Z",
        "entity_refs": [{"entity_type": "device", "canonical_value": "DEV-77", "is_synthetic": True}],
        "model_name": "fingraph-lgb",
        "model_version": "v1",
        "score": 0.92,
        "risk_level": "high",
        "evidence_refs": ["tx-9001"],
        "dataset_id": "paysim-test",
    }
    ev2 = {
        "event_id": "inc-9002",
        "domain": "network",
        "event_type": "flow_spike",
        "event_time": "2026-12-05T12:20:00Z",
        "entity_refs": [{"entity_type": "device", "canonical_value": "DEV-77", "is_synthetic": True}],
        "model_name": "sentinel-ae",
        "model_version": "v1",
        "score": 0.85,
        "risk_level": "high",
        "evidence_refs": ["fl-9002"],
        "dataset_id": "sentinel-test",
    }
    assert client.post("/incidents", json=ev1).status_code == 201
    assert client.post("/incidents", json=ev2).status_code == 201

    corr = client.post("/cases/correlate", json={"window_minutes": 60})
    assert corr.status_code == 200
    assert corr.json()["cases_count"] == 1
    cid = corr.json()["cases"][0]["case_id"]

    inv = client.post(f"/cases/{cid}/investigate")
    assert inv.status_code == 200
    assert inv.json()["case_id"] == cid
    assert inv.json()["action_requires_human_approval"] is True

    rev = client.post(
        f"/cases/{cid}/review",
        json={"analyst_id": "soc-1", "verdict": "confirmed", "notes": "Matched synthetic device"},
    )
    assert rev.status_code == 200
    assert rev.json()["case"]["status"] == "confirmed"

    blocked = client.post(
        f"/cases/{cid}/actions",
        json={"action_type": "block_ip", "analyst_id": "soc-1", "analyst_approved": True},
    )
    assert blocked.status_code == 200
    assert blocked.json()["allowed"] is False

    allowed = client.post(
        f"/cases/{cid}/actions",
        json={
            "action_type": "add_case_note",
            "analyst_id": "soc-1",
            "analyst_approved": True,
            "payload": {"note": "Escalated to tier-2 queue"},
        },
    )
    assert allowed.status_code == 200
    assert allowed.json()["allowed"] is True
    assert allowed.json()["verified_result"] is True

    logs = client.get("/audit-logs")
    assert logs.status_code == 200
    assert len(logs.json()) == 2
