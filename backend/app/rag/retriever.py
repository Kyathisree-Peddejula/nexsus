from dataclasses import dataclass
from typing import Any

from backend.app.policies.guardrails import sanitize_untrusted_text


@dataclass(frozen=True)
class KnowledgeChunk:
    doc_id: str
    title: str
    section: str
    text: str


DEFAULT_CORPUS: list[KnowledgeChunk] = [
    KnowledgeChunk(
        doc_id="doc-101",
        title="NEXSUS Correlation & Synthetic Link Guide",
        section="Entity Correlation Rules",
        text=(
            "Incidents sharing a canonical entity within a configured time window form a candidate case. "
            "Cross-domain links using synthetic mappings are explicitly flagged as synthetic and are not "
            "real-world identity proof."
        ),
    ),
    KnowledgeChunk(
        doc_id="doc-102",
        title="Fraud & Network Triage Playbook",
        section="Response Steps",
        text=(
            "For high-score fraud transfers paired with anomalous network flows, inspect source records, "
            "check SHAP feature contributions as model behavior rather than causation, and route reversible "
            "review tasks for human approval."
        ),
    ),
    KnowledgeChunk(
        doc_id="doc-103",
        title="Model Score & Anomaly Interpretation",
        section="Scoring Caveats",
        text=(
            "Un-calibrated ML risk scores and autoencoder reconstruction errors indicate deviation or risk "
            "priority rather than calibrated probability or confirmed malicious intent."
        ),
    ),
]


class ThreatIntelRetriever:
    def __init__(self, chunks: list[KnowledgeChunk] | None = None, min_score: float = 0.15) -> None:
        self.chunks = chunks if chunks is not None else list(DEFAULT_CORPUS)
        self.min_score = min_score

    def search(self, query: str, top_k: int = 3) -> dict[str, Any]:
        terms = {t.strip(".,?!:;()[]\"'").lower() for t in query.split() if len(t.strip(".,?!:;()[]\"'")) > 2}
        scored: list[tuple[float, KnowledgeChunk]] = []

        for chunk in self.chunks:
            words = {w.strip(".,?!:;()[]\"'").lower() for w in f"{chunk.title} {chunk.section} {chunk.text}".split()}
            if not terms:
                score = 0.0
            else:
                overlap = len(terms & words)
                score = overlap / max(1, len(terms))
            if score >= self.min_score:
                scored.append((round(score, 4), chunk))

        scored.sort(key=lambda item: item[0], reverse=True)
        top = scored[:top_k]

        if not top:
            return {
                "sufficient_evidence": False,
                "abstention_reason": "No retrieved playbook passage met the relevance threshold.",
                "passages": [],
            }

        passages: list[dict[str, Any]] = []
        any_injection_flagged = False
        for score, ch in top:
            clean_text, flagged = sanitize_untrusted_text(ch.text)
            any_injection_flagged = any_injection_flagged or flagged
            passages.append(
                {
                    "doc_id": ch.doc_id,
                    "title": ch.title,
                    "section": ch.section,
                    "relevance_score": score,
                    "text": clean_text,
                    "injection_sanitized": flagged,
                }
            )

        return {
            "sufficient_evidence": True,
            "abstention_reason": None,
            "prompt_injection_detected": any_injection_flagged,
            "passages": passages,
        }
