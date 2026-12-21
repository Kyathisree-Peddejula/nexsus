from __future__ import annotations
import json
from pathlib import Path
from fastapi import FastAPI
from backend.app.middleware_config import configure_cors
from backend.app.investigator.router import router as investigator_router

app = FastAPI(title="NEXSUS API", version="2.0.0")
configure_cors(app)
app.include_router(investigator_router)

@app.get("/health")
def health() -> dict:
    return {"status": "ok"}

@app.get("/cases")
def list_cases() -> list[dict]:
    demo = Path("data/demo_cases.json")
    if not demo.exists():
        return []
    raw = json.loads(demo.read_text(encoding="utf-8"))
    if isinstance(raw, dict):
        return list(raw.values())
    return raw if isinstance(raw, list) else []

@app.get("/incidents")
def get_incidents():
    return _demo_incidents()
def get_audit():
    return []

@app.get("/benchmarks")
def get_benchmarks():
    return {"fingraph": [], "sentinel": []}

@app.get("/audit-logs")
def get_audit_logs():
    return _demo_audit_logs()
