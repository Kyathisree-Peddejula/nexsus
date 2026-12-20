from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


def compute_audit_hash(prev_hash: str, payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(f"{prev_hash}|{canonical}".encode("utf-8")).hexdigest()


def validate_evidence_refs(evidence_refs: list[str], known_incident_ids: set[str]) -> dict[str, list[str]]:
    verified = [ref for ref in evidence_refs if ref in known_incident_ids]
    unverified = [ref for ref in evidence_refs if ref not in known_incident_ids]
    return {"verified": verified, "unverified": unverified}


def load_model_metrics(path: str = "backend/artifacts/model_metrics.json") -> dict[str, Any]:
    artifact = Path(path)
    if not artifact.exists():
        return {"status": "unavailable", "loaded": False, "models": {}}
    data = json.loads(artifact.read_text(encoding="utf-8"))
    return {"status": "loaded", "loaded": True, "models": data}
