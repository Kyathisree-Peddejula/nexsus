from datetime import datetime, timedelta, timezone
import networkx as nx
from backend.app.schemas.event import SharedEvent


def build_entity_graph(events: list[SharedEvent]) -> nx.Graph:
    graph = nx.Graph()
    for ev in events:
        graph.add_node(
            ev.event_id,
            kind="incident",
            domain=ev.domain,
            score=ev.score,
            event_time=ev.event_time.isoformat(),
        )
        for ent in ev.entity_refs:
            node_id = f"{ent.entity_type}:{ent.canonical_value}"
            graph.add_node(
                node_id,
                kind="entity",
                entity_type=ent.entity_type,
                canonical_value=ent.canonical_value,
                is_synthetic=ent.is_synthetic,
            )
            graph.add_edge(
                ev.event_id,
                node_id,
                relation="references_entity",
                is_synthetic=ent.is_synthetic,
            )
    return graph


def correlate_events(events: list[SharedEvent], window_minutes: int = 60) -> list[dict]:
    window = timedelta(minutes=window_minutes)
    sorted_events = sorted(events, key=lambda e: e.event_time)
    cases: list[dict] = []
    for i in range(len(sorted_events)):
        for j in range(i + 1, len(sorted_events)):
            a, b = sorted_events[i], sorted_events[j]
            if abs(b.event_time - a.event_time) > window:
                continue
            a_map = {(e.entity_type, e.canonical_value): e.is_synthetic for e in a.entity_refs}
            b_map = {(e.entity_type, e.canonical_value): e.is_synthetic for e in b.entity_refs}
            shared_keys = set(a_map.keys()) & set(b_map.keys())
            if not shared_keys:
                continue
            shared_list = [
                {
                    "entity_type": k[0],
                    "canonical_value": k[1],
                    "is_synthetic": bool(a_map[k] or b_map[k]),
                }
                for k in sorted(shared_keys)
            ]
            has_cross_domain = a.domain != b.domain
            high_risk = a.score >= 0.8 or b.score >= 0.8
            severity = "high" if (has_cross_domain and high_risk) else ("medium" if shared_list else "low")
            cases.append(
                {
                    "case_id": f"case-{len(cases) + 1:04d}",
                    "incident_ids": [a.event_id, b.event_id],
                    "shared_entities": shared_list,
                    "correlation_rule": "shared_entity_within_time_window",
                    "window_minutes": window_minutes,
                    "severity": severity,
                }
            )
    return cases


if __name__ == "__main__":
    t0 = datetime(2026, 12, 5, 10, 0, tzinfo=timezone.utc)
    demo_events = [
        SharedEvent(
            event_id="inc-1001",
            domain="fraud",
            event_type="suspicious_transfer",
            event_time=t0,
            entity_refs=[{"entity_type": "device", "canonical_value": "D501", "is_synthetic": True}],
            model_name="fingraph-lgb",
            model_version="v1",
            score=0.94,
            risk_level="high",
            evidence_refs=["txn-4501"],
            dataset_id="paysim-demo",
        ),
        SharedEvent(
            event_id="inc-1002",
            domain="network",
            event_type="dos_anomaly",
            event_time=t0 + timedelta(minutes=15),
            entity_refs=[{"entity_type": "device", "canonical_value": "D501", "is_synthetic": True}],
            model_name="sentinel-ae",
            model_version="v1",
            score=0.88,
            risk_level="high",
            evidence_refs=["flow-88"],
            dataset_id="sentinel-demo",
        ),
        SharedEvent(
            event_id="inc-1003",
            domain="network",
            event_type="port_scan",
            event_time=t0 + timedelta(minutes=10),
            entity_refs=[{"entity_type": "device", "canonical_value": "D999", "is_synthetic": False}],
            model_name="sentinel-if",
            model_version="v1",
            score=0.72,
            risk_level="medium",
            evidence_refs=["flow-89"],
            dataset_id="sentinel-demo",
        ),
    ]
    g = build_entity_graph(demo_events)
    linked = correlate_events(demo_events, window_minutes=60)
    print(f"Graph nodes={g.number_of_nodes()}, edges={g.number_of_edges()}, cases_created={len(linked)}")
    for c in linked:
        print(c)
