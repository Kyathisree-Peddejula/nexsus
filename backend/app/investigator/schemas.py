from __future__ import annotations
from typing import Literal
from pydantic import BaseModel, Field

class EvidenceClaim(BaseModel):
    claim: str
    evidence_refs: list[str] = Field(default_factory=list)

class Hypothesis(BaseModel):
    text: str
    supporting: list[str] = Field(default_factory=list)
    contradicting: list[str] = Field(default_factory=list)

class KnowledgeSource(BaseModel):
    document_id: str
    section: str
    chunk_id: str | None = None

class InvestigatorReport(BaseModel):
    case_id: str
    source_mode: Literal["llm_generated", "templated"] = "templated"
    evidence_status: Literal["sufficient", "insufficient_evidence"] = "insufficient_evidence"
    executive_summary: str
    observed_evidence: list[EvidenceClaim] = Field(default_factory=list)
    model_findings: list[str] = Field(default_factory=list)
    hypotheses: list[Hypothesis] = Field(default_factory=list)
    knowledge_sources: list[KnowledgeSource] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    recommended_next_steps: list[str] = Field(default_factory=list)
    action_requires_human_approval: bool = True
