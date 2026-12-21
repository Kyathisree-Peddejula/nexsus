import os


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
from backend.app.gate2.router import router as gate2_router
app.include_router(gate2_router)





raw_origins = os.getenv(


    "CORS_ORIGINS",


    "http://localhost:5173,http://127.0.0.1:5173",


)


allowed_origins = [o.strip().rstrip("/") for o in raw_origins.split(",") if o.strip()]





app.add_middleware(


    CORSMiddleware,


    allow_origins=allowed_origins,


    allow_credentials=False,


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





@app.get("/incidents/{incident_id}")


def get_incident(incident_id: str):


    rows = repo.list_incidents() if hasattr(repo, "list_incidents") else []


    for row in rows:


        item = row if isinstance(row, dict) else getattr(row, "__dict__", {})


        if str(item.get("id") or item.get("incident_id")) == incident_id:


            return item


    raise HTTPException(status_code=404, detail="Incident not found")








@app.get("/cases/{case_id}/graph")


def get_case_graph(case_id: str):


    case = repo.get_case(case_id) if hasattr(repo, "get_case") else None


    if not case:


        raise HTTPException(status_code=404, detail="Case not found")


    nodes = [


        {"id": case_id, "label": case_id, "type": "case", "synthetic": False},


    ]


    edges = []


    event_ids = case.get("event_ids") or case.get("incident_ids") or []


    for eid in event_ids:


        nodes.append({"id": eid, "label": eid, "type": "incident", "synthetic": False})


        edges.append({"source": eid, "target": case_id, "label": "member_of", "synthetic": False})


    for entity in case.get("shared_entities") or []:


        ent_id = f"entity:{entity}"


        is_synth = str(entity).upper().startswith("DEV-")


        nodes.append({"id": ent_id, "label": entity, "type": "entity", "synthetic": is_synth})


        edges.append({"source": ent_id, "target": case_id, "label": "shared_entity", "synthetic": is_synth})


    return {"case_id": case_id, "nodes": nodes, "edges": edges}








@app.get("/models/metrics")
def get_model_metrics():
    from backend.app.gate2.contracts import load_model_metrics

    data = load_model_metrics()
    if isinstance(data, dict) and any(data.get(k) is not None for k in ("fingraph", "sentinel", "correlation", "models")):
        return data

    eval_dir = Path(__file__).resolve().parents[3] / "docs" / "evaluation"
    if not eval_dir.is_dir():
        eval_dir = Path("docs/evaluation")
    artifacts = {}
    for key, fname in (
        ("fingraph", "fingraph_eval.json"),
        ("sentinel", "sentinel_eval.json"),
        ("correlation", "correlation_eval.json"),
    ):
        fp = eval_dir / fname
        artifacts[key] = json.loads(fp.read_text(encoding="utf-8")) if fp.exists() else None
    return {
        "source_dir": str(eval_dir),
        **artifacts,
        "honesty_summary": {
            "fingraph_synthetic_or_sample": (artifacts["fingraph"] or {}).get("is_synthetic_or_sample"),
            "sentinel_is_synthetic": (artifacts["sentinel"] or {}).get("is_synthetic"),
            "sentinel_badge": (artifacts["sentinel"] or {}).get("data_honesty_badge"),
            "correlation_is_synthetic": (artifacts["correlation"] or {}).get("is_synthetic"),
            "correlation_badge": (artifacts["correlation"] or {}).get("data_honesty_badge"),
        },
    }
@app.post("/admin/ingest/demo")


def ingest_demo_data():


    if os.getenv("ALLOW_DEMO_INGEST", "true").lower() != "true":


        raise HTTPException(status_code=403, detail="Demo ingest disabled")


    return {"status": "ok", "message": "Demo store ready", "cases": repo.list_cases() if hasattr(repo, "list_cases") else []}



