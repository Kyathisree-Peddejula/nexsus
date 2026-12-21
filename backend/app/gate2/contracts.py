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


def _repo_root() -> Path:
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "docs" / "evaluation").is_dir():
            return parent
    return here.parents[3]


def _read_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8-sig"))


def load_model_metrics(path: str | None = None) -> dict[str, Any]:
    if path:
        artifact = Path(path)
        if not artifact.exists():
            return {"status": "unavailable", "loaded": False, "models": {}, "source_path": str(artifact)}
        data = json.loads(artifact.read_text(encoding="utf-8-sig"))
        return {"status": "loaded", "loaded": True, "models": data, "source_path": str(artifact)}

    eval_dir = _repo_root() / "docs" / "evaluation"
    fingraph = _read_json_if_exists(eval_dir / "fingraph_eval.json")
    sentinel = _read_json_if_exists(eval_dir / "sentinel_eval.json")
    correlation = _read_json_if_exists(eval_dir / "correlation_eval.json")

    loaded_artifacts = {
        name: payload
        for name, payload in (
            ("fingraph", fingraph),
            ("sentinel", sentinel),
            ("correlation", correlation),
        )
        if payload is not None
    }

    if loaded_artifacts:
        return {
            "status": "loaded",
            "loaded": True,
            "source_dir": str(eval_dir),
            "models": loaded_artifacts,
            "fingraph": fingraph,
            "sentinel": sentinel,
            "correlation": correlation,
            "honesty_summary": {
                "fingraph_synthetic_or_sample": (fingraph or {}).get("is_synthetic_or_sample"),
                "sentinel_is_synthetic": (sentinel or {}).get("is_synthetic"),
                "sentinel_badge": (sentinel or {}).get("data_honesty_badge"),
                "correlation_is_synthetic": (correlation or {}).get("is_synthetic"),
                "correlation_badge": (correlation or {}).get("data_honesty_badge"),
            },
        }

    legacy = _repo_root() / "artifacts" / "model_metrics.json"
    if legacy.exists():
        data = json.loads(legacy.read_text(encoding="utf-8-sig"))
        return {"status": "loaded", "loaded": True, "models": data, "source_path": str(legacy)}

    return {"status": "unavailable", "loaded": False, "models": {}, "source_dir": str(eval_dir)}


