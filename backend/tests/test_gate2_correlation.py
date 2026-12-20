from backend.app.gate2.correlation import correlate_incidents


def test_multi_entity_correlation_and_synthetic_flag():
    incidents = [
        {"id": "inc-1", "domain": "fraud", "severity": "high", "device_id": "DEV-77", "account_id": "ACC-1"},
        {"id": "inc-2", "domain": "network", "severity": "medium", "device_id": "DEV-77", "ip": "10.0.0.5"},
    ]
    synthetic = [{"source": "inc:inc-1", "target": "ip:10.0.0.5", "relation": "synthetic_demo"}]
    graph = correlate_incidents(incidents, synthetic_links=synthetic)

    assert any(c["entity"] == "device_id:DEV-77" and c["incident_ids"] == ["inc-1", "inc-2"] for c in graph["clusters"])
    assert any(e["verified"] is False for e in graph["edges"])
