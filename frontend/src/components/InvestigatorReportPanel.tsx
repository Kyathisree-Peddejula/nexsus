import React from "react";

export interface EvidenceItemLike {
  claim: string;
  evidence_refs?: string[];
  evidence_type?: string;
}

export interface HypothesisLike {
  text: string;
  supporting?: string[];
  contradicting?: string[];
}

export interface ModelFindingLike {
  incident_id?: string;
  domain?: string;
  model_name?: string;
  score?: number;
}

export interface InvestigatorReportLike {
  case_id?: string;
  engine?: string;
  executive_summary?: string;
  observed_evidence?: EvidenceItemLike[];
  model_findings?: ModelFindingLike[];
  hypotheses?: HypothesisLike[];
  missing_information?: string[];
  recommended_next_steps?: string[];
  action_requires_human_approval?: boolean;
}

interface InvestigatorReportPanelProps {
  report: InvestigatorReportLike | null;
  busy: boolean;
  cardStyle: React.CSSProperties;
  formatEvidenceLine: (claim: string) => string;
  pillStyle: (tone: "high" | "medium" | "ok" | "warn" | "bad" | "ink") => React.CSSProperties;
}

function getSynthesisBadge(engine?: string): { label: string; tone: "high" | "medium" | "ok" | "warn" | "bad" | "ink" } {
  const norm = (engine ?? "").toLowerCase();
  if (norm.includes("llm") || norm.includes("hybrid") || norm.includes("rag")) {
    return { label: "LLM-generated", tone: "ink" };
  }
  return { label: "Templated", tone: "warn" };
}

export const InvestigatorReportPanel: React.FC<InvestigatorReportPanelProps> = ({
  report,
  busy,
  cardStyle,
  formatEvidenceLine,
  pillStyle,
}) => {
  const hasEvidence = Boolean(report?.observed_evidence?.length);
  const hasFindings = Boolean(report?.model_findings?.length);
  const hasSummary = Boolean(report?.executive_summary);

  const steps = [
    { key: "evidence", label: "Evidence", done: hasEvidence, active: busy && !hasEvidence },
    { key: "models", label: "Model Findings", done: hasFindings, active: busy && hasEvidence && !hasFindings },
    { key: "synthesis", label: "Report Synthesis", done: hasSummary, active: busy && hasFindings && !hasSummary },
    { key: "approval", label: "Approval Gate", done: Boolean(report), active: false },
  ];

  const synthesisBadge = getSynthesisBadge(report?.engine);

  return (
    <section className="editorial-card" style={cardStyle}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8 }}>
        <h3 className="editorial-serif" style={{ margin: 0, fontSize: 22, fontWeight: 400 }}>
          AI Investigator Report
        </h3>
        <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
          {report?.engine && (
            <span style={pillStyle("ink")}>Engine: {report.engine}</span>
          )}
          <span style={pillStyle(report?.action_requires_human_approval === false ? "ok" : "warn")}>
            {report?.action_requires_human_approval === false ? "Reviewed" : "Human Approval Required"}
          </span>
        </div>
      </div>

      <div
        aria-label="Investigator progress steps"
        style={{
          marginTop: 12,
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(130px, 1fr))",
          gap: 8,
        }}
      >
        {steps.map((step, idx) => {
          const bg = step.active ? "#fef3c7" : step.done ? "#f4f4f5" : "#faf9f6";
          const border = step.active ? "#b45309" : step.done ? "#a1a1aa" : "#e4e1d8";
          const color = step.active ? "#92400e" : "#18181b";
          return (
            <div
              key={step.key}
              style={{
                padding: "8px 10px",
                borderRadius: 8,
                background: bg,
                border: `1px solid ${border}`,
                color,
                fontSize: 12,
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                gap: 6,
              }}
            >
              <span>{idx + 1}. {step.label}</span>
              <strong style={{ fontSize: 10, textTransform: "uppercase" }}>
                {step.active ? "Running" : step.done ? "Done" : "Pending"}
              </strong>
            </div>
          );
        })}
      </div>

      {report ? (
        <div style={{ marginTop: 14, display: "grid", gap: 14 }}>
          <div>
            <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 4 }}>
              <strong style={{ color: "#3f3f46", fontSize: 12, letterSpacing: "0.06em", textTransform: "uppercase" }}>
                Executive Summary
              </strong>
              <span style={pillStyle(synthesisBadge.tone)}>{synthesisBadge.label}</span>
            </div>
            <p style={{ margin: 0, color: "#18181b", lineHeight: 1.65 }}>{report.executive_summary}</p>
          </div>

          <div>
            <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 4 }}>
              <strong style={{ color: "#3f3f46", fontSize: 12, letterSpacing: "0.06em", textTransform: "uppercase" }}>
                Observed Evidence
              </strong>
              <span style={pillStyle("warn")}>Templated</span>
            </div>
            <ul style={{ margin: "6px 0 0", paddingLeft: 20, color: "#3f3f46" }}>
              {(report.observed_evidence || []).map((ev, idx) => (
                <li key={idx}>
                  {formatEvidenceLine(ev.claim)}
                  {ev.evidence_refs?.length ? ` (${ev.evidence_refs.join(", ")})` : ""}
                </li>
              ))}
            </ul>
          </div>

          {(report.hypotheses || []).length > 0 && (
            <div>
              <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 4 }}>
                <strong style={{ color: "#3f3f46", fontSize: 12, letterSpacing: "0.06em", textTransform: "uppercase" }}>
                  Hypotheses
                </strong>
                <span style={pillStyle(synthesisBadge.tone)}>{synthesisBadge.label}</span>
              </div>
              <ul style={{ margin: "6px 0 0", paddingLeft: 20, color: "#3f3f46" }}>
                {(report.hypotheses || []).map((h, idx) => (
                  <li key={idx}>{h.text}</li>
                ))}
              </ul>
            </div>
          )}

          {(report.recommended_next_steps || []).length > 0 && (
            <div>
              <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 4 }}>
                <strong style={{ color: "#3f3f46", fontSize: 12, letterSpacing: "0.06em", textTransform: "uppercase" }}>
                  Recommended Next Steps
                </strong>
                <span style={pillStyle("warn")}>Templated</span>
              </div>
              <ul style={{ margin: "6px 0 0", paddingLeft: 20, color: "#3f3f46" }}>
                {(report.recommended_next_steps || []).map((s, idx) => (
                  <li key={idx}>{s}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      ) : (
        <p style={{ color: "#71717a", marginTop: 12 }}>
          Click &ldquo;Run Bounded Investigator&rdquo; to generate a cited summary.
        </p>
      )}
    </section>
  );
};
