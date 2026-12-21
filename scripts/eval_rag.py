from __future__ import annotations
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app.rag.retriever import search_knowledge

EVAL_SET = [
    ("How are incidents mapped across domains?", "nexsus-scoring-fields", True),
    ("What does FinGraph score?", "nexsus-scoring-fields", True),
    ("What does Sentinel score?", "nexsus-scoring-fields", True),
    ("What are event_id and entity_refs?", "nexsus-scoring-fields", True),
    ("How do payment fraud alerts differ from network alerts?", "nexsus-scoring-fields", True),
    ("How are cases correlated?", "nexsus-correlation-rules", True),
    ("Are cross-domain links synthetic?", "nexsus-correlation-rules", True),
    ("How should synthetic links stay labelled?", "nexsus-correlation-rules", True),
    ("What time window groups incidents?", "nexsus-correlation-rules", True),
    ("Which actions are blocked by policy?", "nexsus-policy-guardrails", True),
    ("Is block_ip allowed?", "nexsus-policy-guardrails", True),
    ("Does policy run outside the LLM?", "nexsus-policy-guardrails", True),
    ("When is human approval required?", "nexsus-policy-guardrails", True),
    ("What happens if evidence is below threshold?", "nexsus-investigator-citations", True),
    ("What must every claim cite?", "nexsus-investigator-citations", True),
    ("Best chocolate chip cookie baking temperature?", None, False),
    ("Current Premier League standings?", None, False),
    ("Live balance of customer account 999?", None, False),
    ("How to SSH into production router?", None, False),
    ("Who won the 1998 World Cup?", None, False),
]

def main() -> None:
    r3 = r5 = oos_total = oos_abstain = 0
    rows = []
    for q, expected_doc, in_scope in EVAL_SET:
        out = search_knowledge(q, k=5)
        docs = [p["metadata"]["document_id"] for p in out["passages"]]
        if in_scope:
            hit3 = expected_doc in docs[:3]
            hit5 = expected_doc in docs[:5]
            r3 += int(hit3); r5 += int(hit5)
            rows.append({"query": q, "in_scope": True, "expected": expected_doc, "hit3": hit3, "hit5": hit5, "status": out["status"]})
        else:
            oos_total += 1
            abstained = out["status"] == "insufficient_support"
            oos_abstain += int(abstained)
            rows.append({"query": q, "in_scope": False, "abstained": abstained, "top_score": out["top_score"]})
    in_total = len(EVAL_SET) - oos_total
    report = {
        "total_queries": len(EVAL_SET),
        "recall_at_3": round(r3 / in_total, 4),
        "recall_at_5": round(r5 / in_total, 4),
        "abstention_rate_oos": round(oos_abstain / oos_total, 4),
        "results": rows,
    }
    out_path = Path("docs/evaluation/rag.json")
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "results"}, indent=2))

if __name__ == "__main__":
    main()
