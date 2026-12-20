from __future__ import annotations

from collections import defaultdict
from typing import Any

ENTITY_KEYS = ("device_id", "ip", "account_id", "user_id")


def correlate_incidents(
    incidents: list[dict[str, Any]],
    *,
    synthetic_links: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    buckets: dict[tuple[str, str], list[str]] = defaultdict(list)
    nodes: dict[str, dict[str, Any]] = {}
    edges: list[dict[str, Any]] = []

    for inc in incidents:
        inc_id = str(inc["id"])
        nodes[f"inc:{inc_id}"] = {
            "id": f"inc:{inc_id}",
            "kind": "incident",
            "domain": inc.get("domain", "unknown"),
            "severity": inc.get("severity", "medium"),
            "verified": True,
        }
        for key in ENTITY_KEYS:
            val = inc.get(key)
            if not val:
                continue
            ent_id = f"{key}:{val}"
            nodes.setdefault(ent_id, {"id": ent_id, "kind": key, "value": val, "verified": True})
            buckets[(key, str(val))].append(inc_id)
            edges.append({"source": f"inc:{inc_id}", "target": ent_id, "relation": f"has_{key}", "verified": True})

    clusters: list[dict[str, Any]] = []
    for (key, val), inc_ids in buckets.items():
        if len(inc_ids) > 1:
            clusters.append({"entity": f"{key}:{val}", "incident_ids": sorted(set(inc_ids)), "verified": True})

    for link in synthetic_links or []:
        src = link["source"]
        dst = link["target"]
        nodes.setdefault(src, {"id": src, "kind": "synthetic", "verified": False})
        nodes.setdefault(dst, {"id": dst, "kind": "synthetic", "verified": False})
        edges.append({"source": src, "target": dst, "relation": link.get("relation", "synthetic_demo"), "verified": False})

    return {"nodes": list(nodes.values()), "edges": edges, "clusters": clusters}
