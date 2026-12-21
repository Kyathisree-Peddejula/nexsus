from __future__ import annotations
import json
from pathlib import Path
from typing import Any
from backend.app.rag.retriever import search_knowledge

ALLOWED_TOOLS = frozenset({
    "get_case",
    "get_incident",
    "get_related_entities",
    "get_explanation",
    "search_knowledge",
    "save_report",
})

DATA_ROOT = Path(__file__).resolve().parents[3] / "data"
REPORTS_DIR = DATA_ROOT / "investigator_reports"

def _load_fixture_cases() -> dict[str, dict[str, Any]]:
    fixture = DATA_ROOT / "demo_cases.json"
    if fixture.exists():
        rows = json.loads(fixture.read_text(encoding="utf-8"))
        if isinstance(rows, dict):
            return rows
        if isinstance(rows, list):
            return {str(r.get("case_id")): r for r in rows if r.get("case_id")}
    return {}

def get_case(case_id: str, store: dict[str, Any] | None = None) -> dict[str, Any] | None:
    if store and isinstance(store.get("cases"), dict) and case_id in store["cases"]:
        return store["cases"][case_id]
    return _load_fixture_cases().get(case_id)

def get_incident(incident_id: str, store: dict[str, Any] | None = None) -> dict[str, Any] | None:
    if store and isinstance(store.get("incidents"), dict):
        return store["incidents"].get(incident_id)
    return None

def get_related_entities(case: dict[str, Any]) -> list[dict[str, Any]]:
    raw = case.get("entities") or case.get("related_entities") or []
    out: list[dict[str, Any]] = []
    for item in raw:
        if isinstance(item, dict):
            out.append({
                "entity": str(item.get("entity") or item.get("id") or "unknown"),
                "type": str(item.get("type") or "entity"),
                "synthetic": bool(item.get("synthetic", False)),
            })
        else:
            out.append({"entity": str(item), "type": "entity", "synthetic": False})
    return out

def get_explanation(incident_ids: list[str], store: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    exps: list[dict[str, Any]] = []
    inc_map = (store or {}).get("incidents") or {}
    for iid in incident_ids:
        inc = inc_map.get(iid) or {}
        if inc.get("explanation") is not None:
            exps.append({"incident_id": iid, "explanation": inc["explanation"]})
    return exps

def tool_search_knowledge(query: str, k: int = 5) -> dict[str, Any]:
    return search_knowledge(query=query, k=k)

def save_report(case_id: str, report_dict: dict[str, Any]) -> str:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    out = REPORTS_DIR / f"{case_id}.json"
    out.write_text(json.dumps(report_dict, indent=2), encoding="utf-8")
    return str(out)
