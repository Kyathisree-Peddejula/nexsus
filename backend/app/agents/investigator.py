import json
from typing import Any, TypedDict

from backend.app.policies.guardrails import (
    evaluate_action_policy,
    execute_sandbox_action_with_verification,
    sanitize_untrusted_text,
)
from backend.app.rag.retriever import ThreatIntelRetriever

try:
    from langgraph.graph import END, StateGraph

    HAS_LANGGRAPH = True
except ImportError:
    HAS_LANGGRAPH = False


class InvestigatorState(TypedDict, total=False):
    case_id: str
    case_record: dict[str, Any]
    incidents: list[dict[str, Any]]
    entities: list[dict[str, Any]]
    explanations: list[dict[str, Any]]
    rag_result: dict[str, Any]
    missing_information: list[str]
    report: dict[str, Any]


class BoundedInvestigator:
    """Bounded investigator with allow-listed read tools and structured cited output."""

    def __init__(
        self,
        cases_store: dict[str, dict[str, Any]],
        incidents_store: dict[str, dict[str, Any]],
        explanations_store: dict[str, dict[str, Any]] | None = None,
        retriever: ThreatIntelRetriever | None = None,
    ) -> None:
        self.cases_store = cases_store
        self.incidents_store = incidents_store
        self.explanations_store = explanations_store or {}
        self.retriever = retriever or ThreatIntelRetriever()
        self._graph = self._build_graph() if HAS_LANGGRAPH else None

    # Allow-listed read-only tools
    def get_case(self, case_id: str) -> dict[str, Any]:
        allowed, reason, _ = evaluate_action_policy("get_case", analyst_approved=True)
        if not allowed:
            raise PermissionError(reason)
        return self.cases_store.get(case_id, {})

    def get_incident(self, incident_id: str) -> dict[str, Any]:
        allowed, reason, _ = evaluate_action_policy("get_incident", analyst_approved=True)
        if not allowed:
            raise PermissionError(reason)
        return self.incidents_store.get(incident_id, {})

    def get_related_entities(self, case_record: dict[str, Any]) -> list[dict[str, Any]]:
        allowed, reason, _ = evaluate_action_policy("get_related_entities", analyst_approved=True)
        if not allowed:
            raise PermissionError(reason)
        return list(case_record.get("shared_entities", []))

    def get_explanation(self, incident_id: str) -> dict[str, Any]:
        allowed, reason, _ = evaluate_action_policy("get_explanation", analyst_approved=True)
        if not allowed:
            raise PermissionError(reason)
        return self.explanations_store.get(incident_id, {})

    def search_knowledge(self, query: str) -> dict[str, Any]:
        allowed, reason, _ = evaluate_action_policy("search_knowledge", analyst_approved=True)
        if not allowed:
            raise PermissionError(reason)
        return self.retriever.search(query=query, top_k=3)

    def _node_load_case(self, state: InvestigatorState) -> InvestigatorState:
        cid = state["case_id"]
        rec = self.get_case(cid)
        missing = list(state.get("missing_information", []))
        if not rec:
            missing.append(f"Case '{cid}' was not found in incident store.")
        return {"case_record": rec, "missing_information": missing}

    def _node_gather_evidence(self, state: InvestigatorState) -> InvestigatorState:
        rec = state.get("case_record", {})
        inc_ids = rec.get("incident_ids", [])
        incidents = [self.get_incident(iid) for iid in inc_ids if self.get_incident(iid)]
        entities = self.get_related_entities(rec)
        explanations = [
            {
                "incident_id": iid,
                "explanation": self.get_explanation(iid),
            }
            for iid in inc_ids
            if self.get_explanation(iid)
        ]
        missing = list(state.get("missing_information", []))
        if not incidents:
            missing.append("No underlying incident records retrieved for this case.")
        if not explanations:
            missing.append("Stored SHAP or model feature explanations not attached for all incidents.")
        if any(ent.get("is_synthetic") for ent in entities):
            missing.append("One or more shared entity links rely on synthetic cross-domain mappings.")
        return {
            "incidents": incidents,
            "entities": entities,
            "explanations": explanations,
            "missing_information": missing,
        }

    def _node_retrieve_knowledge(self, state: InvestigatorState) -> InvestigatorState:
        rec = state.get("case_record", {})
        rule = rec.get("correlation_rule", "shared_entity_within_time_window")
        query = f"correlation rule {rule} fraud network response steps score caveats"
        rag_out = self.search_knowledge(query)
        missing = list(state.get("missing_information", []))
        if not rag_out.get("sufficient_evidence"):
            missing.append(rag_out.get("abstention_reason", "Insufficient knowledge base evidence."))
        return {"rag_result": rag_out, "missing_information": missing}

    def _node_build_report(self, state: InvestigatorState) -> InvestigatorState:
        cid = state["case_id"]
        rec = state.get("case_record", {})
        incidents = state.get("incidents", [])
        entities = state.get("entities", [])
        rag_out = state.get("rag_result", {})
        missing = list(dict.fromkeys(state.get("missing_information", [])))

        observed_evidence: list[dict[str, Any]] = []
        inc_ids = [inc.get("event_id", inc.get("id", "unknown")) for inc in incidents]
        if inc_ids and entities:
            ent_labels = [f"{e.get('entity_type')}:{e.get('canonical_value')}" for e in entities]
            observed_evidence.append(
                {
                    "claim": f"Incidents {inc_ids} share entity reference(s) {ent_labels} under rule '{rec.get('correlation_rule', 'n/a')}'.",
                    "evidence_refs": inc_ids,
                    "evidence_type": "correlation",
                }
            )

        model_findings = [
            {
                "incident_id": inc.get("event_id", inc.get("id", "unknown")),
                "domain": inc.get("domain"),
                "model_name": inc.get("model_name"),
                "score": inc.get("score"),
            }
            for inc in incidents
        ]

        knowledge_sources = [
            {
                "doc_id": p["doc_id"],
                "title": p["title"],
                "section": p["section"],
            }
            for p in rag_out.get("passages", [])
        ]

        hypotheses = [
            {
                "text": "Linked activity may indicate coordinated cross-domain probing or account misuse around the shared entity window.",
                "supporting": inc_ids,
                "contradicting": ["Shared entity may be synthetic or time proximity may be coincidental."],
            }
        ]

        raw_summary = (
            f"Case {cid} has severity '{rec.get('severity', 'unknown')}' across {len(incidents)} incident(s)."
            if rec
            else f"Case {cid} could not be verified from stored case records."
        )
        safe_summary, _ = sanitize_untrusted_text(raw_summary)

        report = {
            "case_id": cid,
            "engine": "langgraph" if HAS_LANGGRAPH else "bounded_state_runner",
            "executive_summary": safe_summary,
            "observed_evidence": observed_evidence,
            "model_findings": model_findings,
            "hypotheses": hypotheses,
            "knowledge_sources": knowledge_sources,
            "missing_information": missing,
            "recommended_next_steps": [
                "Inspect raw source transactions/flows and confirm whether shared entity mapping is synthetic.",
                "Record an analyst verdict and approve only low-impact sandbox review actions if warranted.",
            ],
            "action_requires_human_approval": True,
        }
        return {"report": report}

    def _build_graph(self) -> Any:
        graph = StateGraph(InvestigatorState)
        graph.add_node("load_case", self._node_load_case)
        graph.add_node("gather_evidence", self._node_gather_evidence)
        graph.add_node("retrieve_knowledge", self._node_retrieve_knowledge)
        graph.add_node("build_report", self._node_build_report)

        graph.set_entry_point("load_case")
        graph.add_edge("load_case", "gather_evidence")
        graph.add_edge("gather_evidence", "retrieve_knowledge")
        graph.add_edge("retrieve_knowledge", "build_report")
        graph.add_edge("build_report", END)
        return graph.compile()

    def investigate(self, case_id: str) -> dict[str, Any]:
        init_state: InvestigatorState = {"case_id": case_id, "missing_information": []}
        if self._graph is not None:
            final_state = self._graph.invoke(init_state)
        else:
            s1 = self._node_load_case(init_state)
            s2 = self._node_gather_evidence({**init_state, **s1})
            s3 = self._node_retrieve_knowledge({**init_state, **s1, **s2})
            s4 = self._node_build_report({**init_state, **s1, **s2, **s3})
            final_state = s4
        return final_state["report"]


if __name__ == "__main__":
    cases = {
        "case-2001": {
            "case_id": "case-2001",
            "severity": "high",
            "incident_ids": ["inc-1001", "inc-1002"],
            "shared_entities": [{"entity_type": "device", "canonical_value": "D501", "is_synthetic": True}],
            "correlation_rule": "shared_entity_within_time_window",
        }
    }
    incidents = {
        "inc-1001": {"event_id": "inc-1001", "domain": "fraud", "model_name": "fingraph-lgb", "score": 0.94},
        "inc-1002": {"event_id": "inc-1002", "domain": "network", "model_name": "sentinel-ae", "score": 0.88},
    }
    agent = BoundedInvestigator(cases_store=cases, incidents_store=incidents)
    report = agent.investigate("case-2001")
    print(json.dumps(report, indent=2))

    sandbox: dict[str, dict[str, Any]] = {}
    blocked_high = execute_sandbox_action_with_verification(
        "block_ip", "case-2001", "analyst-1", analyst_approved=True, sandbox_state=sandbox
    )
    verified_low = execute_sandbox_action_with_verification(
        "set_case_status_under_review", "case-2001", "analyst-1", analyst_approved=True, sandbox_state=sandbox
    )
    print("High-impact policy check:", blocked_high)
    print("Verified low-impact sandbox action:", verified_low)
