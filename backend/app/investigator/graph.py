from __future__ import annotations
import os
from typing import Any, TypedDict
from .schemas import EvidenceClaim, Hypothesis, InvestigatorReport, KnowledgeSource
from .tools import (
    get_case,
    get_explanation,
    get_incident,
    get_related_entities,
    save_report,
    tool_search_knowledge,
)

class InvestigatorState(TypedDict, total=False):
    case_id: str
    store: dict[str, Any]
    case: dict[str, Any] | None
    not_found: bool
    incidents: list[dict[str, Any]]
    explanations: list[dict[str, Any]]
    entities: list[dict[str, Any]]
    knowledge_status: str
    knowledge_passages: list[dict[str, Any]]
    evidence_sufficient: bool
    missing_items: list[str]
    draft_dict: dict[str, Any]
    validation_errors: list[str]
    retry_count: int
    report: dict[str, Any]
    saved_path: str
    steps: list[str]
    error: str | None
    provider_warning: str | None

def _record(state: InvestigatorState, step: str) -> None:
    state.setdefault("steps", []).append(step)

def load_case(state: InvestigatorState) -> InvestigatorState:
    _record(state, "load_case")
    case = get_case(state["case_id"], state.get("store"))
    if not case:
        state["not_found"] = True
        state["error"] = f"Case not found: {state['case_id']}"
    else:
        state["case"] = case
        state["not_found"] = False
    return state

def get_incidents_node(state: InvestigatorState) -> InvestigatorState:
    _record(state, "get_incidents")
    if state.get("not_found"):
        return state
    case = state["case"] or {}
    ids = [str(x) for x in (case.get("incident_ids") or [])]
    rows: list[dict[str, Any]] = []
    for iid in ids:
        inc = get_incident(iid, state.get("store"))
        rows.append(inc or {"incident_id": iid, "domain": "unknown", "summary": "Referenced incident record"})
    state["incidents"] = rows
    return state

def get_explanations_node(state: InvestigatorState) -> InvestigatorState:
    _record(state, "get_explanations")
    if state.get("not_found"):
        return state
    ids = [str(i.get("incident_id")) for i in (state.get("incidents") or []) if i.get("incident_id")]
    state["explanations"] = get_explanation(ids, state.get("store"))
    return state

def get_related_entities_node(state: InvestigatorState) -> InvestigatorState:
    _record(state, "get_related_entities")
    if state.get("not_found"):
        return state
    state["entities"] = get_related_entities(state.get("case") or {})
    return state

def search_knowledge_node(state: InvestigatorState) -> InvestigatorState:
    _record(state, "search_knowledge")
    if state.get("not_found"):
        return state
    case = state.get("case") or {}
    domains = sorted({str(i.get("domain", "")) for i in (state.get("incidents") or []) if i.get("domain")})
    query = f"case correlation {case.get('title', '')} domains: {', '.join(domains)} policy citations"
    res = tool_search_knowledge(query=query, k=5)
    state["knowledge_status"] = res.get("status", "insufficient_support")
    state["knowledge_passages"] = res.get("passages", []) if res.get("status") == "ok" else []
    return state

def check_evidence_sufficiency(state: InvestigatorState) -> InvestigatorState:
    _record(state, "check_evidence_sufficiency")
    if state.get("not_found"):
        return state
    incidents = state.get("incidents") or []
    explanations = state.get("explanations") or []
    missing: list[str] = []
    if not incidents:
        missing.append("No incidents attached to case.")
    if not explanations:
        missing.append("No stored model explanations available.")
    if state.get("knowledge_status") != "ok":
        missing.append("Knowledge retrieval returned insufficient support.")
    state["missing_items"] = missing
    state["evidence_sufficient"] = len(incidents) > 0
    return state

def _build_templated_report(state: InvestigatorState) -> InvestigatorReport:
    case_id = state["case_id"]
    incidents = state.get("incidents") or []
    passages = state.get("knowledge_passages") or []
    incident_ids = [str(i.get("incident_id")) for i in incidents if i.get("incident_id")]

    claims = [
        EvidenceClaim(
            claim=f"Incident {iid} is linked to case {case_id}.",
            evidence_refs=[iid],
        )
        for iid in incident_ids
    ]
    sources = [
        KnowledgeSource(
            document_id=str(p["metadata"].get("document_id", "unknown")),
            section=str(p["metadata"].get("section", "Overview")),
            chunk_id=str(p["metadata"].get("chunk_id", "")),
        )
        for p in passages
    ]
    missing = list(state.get("missing_items") or [])
    if not incident_ids:
        missing.append("Insufficient evidence: no incident IDs available for grounding.")

    next_steps = [
        f"Review cited runbook {s.document_id} ({s.section}) before taking action."
        for s in sources[:2]
    ] or ["Insufficient evidence: gather verified incident records before recommending remediation."]

    return InvestigatorReport(
        case_id=case_id,
        source_mode="templated",
        evidence_status="sufficient" if incident_ids else "insufficient_evidence",
        executive_summary=(
            f"Templated summary for {case_id}: {len(incident_ids)} linked incident(s), "
            f"{len(sources)} retrieved knowledge passage(s)."
            if incident_ids
            else f"Insufficient evidence for {case_id}; no linked incidents found."
        ),
        observed_evidence=claims,
        model_findings=[f"Stored explanation count: {len(state.get('explanations') or [])}"],
        hypotheses=[
            Hypothesis(
                text="Correlation requires analyst verification; synthetic links remain synthetic.",
                supporting=incident_ids,
                contradicting=[],
            )
        ],
        knowledge_sources=sources,
        missing_information=missing,
        recommended_next_steps=next_steps,
        action_requires_human_approval=True,
    )

def draft_report(state: InvestigatorState) -> InvestigatorState:
    _record(state, "draft_report")
    if state.get("not_found"):
        return state
    provider = (os.getenv("NEXSUS_LLM_PROVIDER") or "").strip().lower()
    api_key = (os.getenv("NEXSUS_LLM_API_KEY") or "").strip()
    if not provider or not api_key:
        state["provider_warning"] = "LLM provider unavailable or unconfigured; using templated report."
        state["draft_dict"] = _build_templated_report(state).model_dump()
        return state
    # Intentionally fall back to templated report unless a real provider client is wired
    state["provider_warning"] = f"Provider '{provider}' client not enabled in offline mode; using templated report."
    state["draft_dict"] = _build_templated_report(state).model_dump()
    return state

def validate_report(state: InvestigatorState) -> InvestigatorState:
    _record(state, "validate_report")
    if state.get("not_found"):
        return state
    errors: list[str] = []
    try:
        parsed = InvestigatorReport.model_validate(state.get("draft_dict") or {})
    except Exception as exc:
        errors.append(f"Schema error: {exc}")
        parsed = None

    valid_refs = {str(i.get("incident_id")) for i in (state.get("incidents") or []) if i.get("incident_id")}
    valid_docs = {
        str(p.get("metadata", {}).get("document_id"))
        for p in (state.get("knowledge_passages") or [])
        if p.get("metadata", {}).get("document_id")
    }

    if parsed is not None:
        for item in parsed.observed_evidence:
            if not item.evidence_refs or not any(r in valid_refs for r in item.evidence_refs):
                errors.append(f"Uncited or invalid evidence_refs on claim: {item.claim}")
        if parsed.knowledge_sources and not valid_docs:
            errors.append("Knowledge citations present without retrieved passages.")
        for ks in parsed.knowledge_sources:
            if ks.document_id not in valid_docs:
                errors.append(f"Unretrieved knowledge source: {ks.document_id}")

    if errors:
        state["validation_errors"] = errors
        retries = int(state.get("retry_count") or 0)
        if retries < 1:
            state["retry_count"] = retries + 1
            state["draft_dict"] = _build_templated_report(state).model_dump()
            return validate_report(state)
        fallback = _build_templated_report(state)
        fallback.missing_information.extend(errors)
        state["report"] = fallback.model_dump()
        return state

    state["validation_errors"] = []
    state["report"] = parsed.model_dump()  # type: ignore[union-attr]
    return state

def save_report_node(state: InvestigatorState) -> InvestigatorState:
    _record(state, "save_report")
    if state.get("not_found"):
        return state
    report_dict = state.get("report") or _build_templated_report(state).model_dump()
    state["saved_path"] = save_report(state["case_id"], report_dict)
    return state

def run_investigation(case_id: str, store: dict[str, Any] | None = None) -> dict[str, Any]:
    state: InvestigatorState = {
        "case_id": case_id,
        "store": store or {},
        "retry_count": 0,
        "steps": [],
    }
    for fn in (
        load_case,
        get_incidents_node,
        get_explanations_node,
        get_related_entities_node,
        search_knowledge_node,
        check_evidence_sufficiency,
        draft_report,
        validate_report,
        save_report_node,
    ):
        state = fn(state)
        if state.get("not_found"):
            break

    if state.get("not_found"):
        return {
            "ok": False,
            "status": 404,
            "error": state.get("error", f"Case not found: {case_id}"),
            "steps": state.get("steps", []),
        }
    return {
        "ok": True,
        "case_id": case_id,
        "report": state.get("report"),
        "steps": state.get("steps", []),
        "validation_errors": state.get("validation_errors", []),
        "provider_warning": state.get("provider_warning"),
        "saved_path": state.get("saved_path"),
    }
