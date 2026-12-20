from fastapi.middleware.cors import CORSMiddleware
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from backend.app.db.repository import NEXSUSRepository
from backend.app.schemas.event import SharedEvent


class CorrelateRequest(BaseModel):
    window_minutes: int = Field(default=60, ge=1, le=10080)


class ReviewRequest(BaseModel):
    analyst_id: str
    verdict: Literal["new", "under_review", "confirmed", "dismissed", "escalated"]
    notes: str = ""


class SandboxActionRequest(BaseModel):
    action_type: str
    analyst_id: str
    analyst_approved: bool = False
    payload: dict[str, Any] = Field(default_factory=dict)
    kill_switch_active: bool = False


store = NEXSUSRepository()
store.ensure_seeded_demo_data()
app = FastAPI(title="NEXSUS Investigation & Correlation API", version="2.0.0-alpha")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/incidents", status_code=201)
def create_incident(event: SharedEvent) -> dict[str, Any]:
    saved = store.upsert_incident(event)
    return {"status": "stored", "event_id": saved.event_id, "event": saved.model_dump(mode="json")}


@app.get("/incidents")
def list_incidents(
    domain: Literal["fraud", "network"] | None = Query(default=None),
    risk_level: Literal["low", "medium", "high", "critical"] | None = Query(default=None),
) -> list[dict[str, Any]]:
    items = store.list_incidents(domain=domain, risk_level=risk_level)
    return [e.model_dump(mode="json") for e in items]


@app.post("/cases/correlate")
def run_correlation(req: CorrelateRequest) -> dict[str, Any]:
    cases = store.recompute_cases(window_minutes=req.window_minutes)
    return {"cases_count": len(cases), "cases": cases}


@app.get("/cases")
def list_cases() -> list[dict[str, Any]]:
    return store.list_cases()


@app.get("/cases/{case_id}")
def get_case(case_id: str) -> dict[str, Any]:
    case = store.get_case(case_id)
    if not case:
        raise HTTPException(status_code=404, detail=f"Case '{case_id}' not found.")
    return case


@app.post("/cases/{case_id}/investigate")
def investigate_case(case_id: str) -> dict[str, Any]:
    report = store.investigate_case(case_id)
    if report is None:
        raise HTTPException(status_code=404, detail=f"Case '{case_id}' not found.")
    return report


@app.post("/cases/{case_id}/review")
def submit_review(case_id: str, req: ReviewRequest) -> dict[str, Any]:
    result = store.record_review(
        case_id=case_id,
        analyst_id=req.analyst_id,
        verdict=req.verdict,
        notes=req.notes,
    )
    if result is None:
        raise HTTPException(status_code=404, detail=f"Case '{case_id}' not found.")
    return result


@app.post("/cases/{case_id}/actions")
def run_case_action(case_id: str, req: SandboxActionRequest) -> dict[str, Any]:
    audit = store.record_sandbox_action(
        case_id=case_id,
        action_type=req.action_type,
        analyst_id=req.analyst_id,
        analyst_approved=req.analyst_approved,
        payload=req.payload,
        kill_switch_active=req.kill_switch_active,
    )
    if audit is None:
        raise HTTPException(status_code=404, detail=f"Case '{case_id}' not found.")
    return audit


@app.get("/audit-logs")
def get_audit_logs() -> list[dict[str, Any]]:
    return store.list_audit_logs()
