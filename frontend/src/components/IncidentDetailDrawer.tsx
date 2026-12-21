import React, { useEffect } from "react";

export interface ShapFeatureLike {
  feature?: string;
  name?: string;
  value?: number;
  contribution?: number;
  shap_value?: number;
}

export interface IncidentDetailLike {
  event_id?: string;
  incident_id?: string;
  id?: string;
  domain?: string;
  event_type?: string;
  event_time?: string;
  timestamp?: string;
  created_at?: string;
  model_name?: string;
  model_version?: string;
  score?: number;
  severity?: string;
  risk_level?: string;
  evidence_refs?: string[];
  dataset_id?: string;
  review_status?: string;
  explanation?: string | Record<string, unknown> | null;
  shap_values?: ShapFeatureLike[] | Record<string, number> | null;
  top_features?: ShapFeatureLike[] | null;
  threshold?: number | null;
  anomaly_threshold?: number | null;
  extra_metadata?: Record<string, unknown> | null;
}

interface IncidentDetailDrawerProps {
  incident: IncidentDetailLike | null;
  onClose: () => void;
}

function normalizeShap(inc: IncidentDetailLike): Array<{ name: string; value: number }> {
  const meta = (inc.extra_metadata ?? {}) as Record<string, unknown>;
  const raw =
    inc.top_features ??
    inc.shap_values ??
    (meta["shap_values"] as ShapFeatureLike[] | Record<string, number> | undefined) ??
    (meta["top_features"] as ShapFeatureLike[] | undefined);

  if (!raw) return [];
  if (Array.isArray(raw)) {
    return raw
      .map((item, idx) => ({
        name: item.feature ?? item.name ?? `feature_${idx + 1}`,
        value: Number(item.shap_value ?? item.contribution ?? item.value ?? 0),
      }))
      .filter((x) => Number.isFinite(x.value));
  }
  if (typeof raw === "object") {
    return Object.entries(raw)
      .map(([name, val]) => ({ name, value: Number(val) }))
      .filter((x) => Number.isFinite(x.value));
  }
  return [];
}

function getThreshold(inc: IncidentDetailLike): number | null {
  const meta = (inc.extra_metadata ?? {}) as Record<string, unknown>;
  const val =
    inc.threshold ??
    inc.anomaly_threshold ??
    (meta["threshold"] as number | undefined) ??
    (meta["anomaly_threshold"] as number | undefined);
  return typeof val === "number" && Number.isFinite(val) ? val : null;
}

function getExplanationText(inc: IncidentDetailLike): string | null {
  const meta = (inc.extra_metadata ?? {}) as Record<string, unknown>;
  const exp = inc.explanation ?? (meta["explanation"] as unknown);
  if (!exp) return null;
  if (typeof exp === "string") return exp.trim() || null;
  if (typeof exp === "object") return JSON.stringify(exp, null, 2);
  return null;
}

export const IncidentDetailDrawer: React.FC<IncidentDetailDrawerProps> = ({
  incident,
  onClose,
}) => {
  useEffect(() => {
    if (!incident) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [incident, onClose]);

  if (!incident) return null;

  const incId = incident.event_id ?? incident.incident_id ?? incident.id ?? "incident";
  const domain = (incident.domain ?? "unknown").toLowerCase();
  const severity = incident.severity ?? incident.risk_level ?? "n/a";
  const score = typeof incident.score === "number" ? incident.score : null;
  const eventTime = incident.event_time ?? incident.timestamp ?? incident.created_at ?? "n/a";
  const evidenceRefs = incident.evidence_refs ?? [];
  const explanationText = getExplanationText(incident);
  const shapFeatures = normalizeShap(incident);
  const threshold = getThreshold(incident);
  const maxAbs = Math.max(0.0001, ...shapFeatures.map((f) => Math.abs(f.value)));

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={`Incident details for ${incId}`}
      onClick={onClose}
      style={{
        position: "fixed",
        inset: 0,
        background: "rgba(24, 24, 27, 0.35)",
        display: "flex",
        justifyContent: "flex-end",
        zIndex: 60,
      }}
    >
      <aside
        onClick={(e) => e.stopPropagation()}
        style={{
          width: "min(480px, 100vw)",
          height: "100%",
          background: "#ffffff",
          borderLeft: "1px solid #d4d0c5",
          padding: 24,
          overflowY: "auto",
          display: "grid",
          gap: 18,
          alignContent: "start",
        }}
      >
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "start", gap: 12 }}>
          <div>
            <div style={{ fontSize: 11, letterSpacing: "0.14em", textTransform: "uppercase", color: "#71717a" }}>
              Incident Detail ? {domain}
            </div>
            <h2 className="editorial-serif" style={{ margin: "4px 0 0", fontSize: 26, fontWeight: 400 }}>
              {incId}
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close incident drawer"
            style={{
              padding: "6px 12px",
              borderRadius: 999,
              border: "1px solid #d4d0c5",
              background: "#f6f4ef",
              color: "#18181b",
              cursor: "pointer",
              fontSize: 12,
            }}
          >
            Close
          </button>
        </div>

        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
            gap: 10,
            padding: 14,
            borderRadius: 10,
            background: "#f6f4ef",
            border: "1px solid #e4e1d8",
            fontSize: 13,
          }}
        >
          <div><span style={{ color: "#71717a" }}>Domain:</span> <strong>{domain}</strong></div>
          <div><span style={{ color: "#71717a" }}>Severity:</span> <strong>{severity}</strong></div>
          <div><span style={{ color: "#71717a" }}>Model:</span> <strong>{incident.model_name ?? "n/a"}</strong></div>
          <div><span style={{ color: "#71717a" }}>Version:</span> <strong>{incident.model_version ?? "n/a"}</strong></div>
          <div><span style={{ color: "#71717a" }}>Score:</span> <strong>{score !== null ? score.toFixed(4) : "n/a"}</strong></div>
          <div><span style={{ color: "#71717a" }}>Event time:</span> <strong>{eventTime}</strong></div>
          <div style={{ gridColumn: "1 / -1" }}>
            <span style={{ color: "#71717a" }}>Source / evidence refs:</span>{" "}
            <strong>{evidenceRefs.length > 0 ? evidenceRefs.join(", ") : "none"}</strong>
          </div>
        </div>

        <section style={{ padding: 16, borderRadius: 10, border: "1px solid #e4e1d8", background: "#ffffff" }}>
          <div style={{ fontSize: 11, letterSpacing: "0.12em", textTransform: "uppercase", color: "#71717a", marginBottom: 8 }}>
            Stored Explanation
          </div>
          {explanationText ? (
            <pre style={{ margin: 0, whiteSpace: "pre-wrap", fontSize: 13, color: "#18181b", lineHeight: 1.55 }}>
              {explanationText}
            </pre>
          ) : (
            <div style={{ padding: 12, borderRadius: 8, background: "#f6f4ef", color: "#52525b", fontSize: 13 }}>
              No explanation stored
            </div>
          )}
        </section>

        {domain.includes("fraud") || domain.includes("fingraph") ? (
          <section style={{ padding: 16, borderRadius: 10, border: "1px solid #e4e1d8", background: "#ffffff" }}>
            <div style={{ fontSize: 11, letterSpacing: "0.12em", textTransform: "uppercase", color: "#71717a", marginBottom: 8 }}>
              FinGraph SHAP Top Features
            </div>
            {shapFeatures.length > 0 ? (
              <div style={{ display: "grid", gap: 10 }}>
                {shapFeatures.slice(0, 8).map((f) => {
                  const pct = Math.min(100, (Math.abs(f.value) / maxAbs) * 100);
                  const increases = f.value >= 0;
                  return (
                    <div key={f.name} style={{ fontSize: 12 }}>
                      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 4 }}>
                        <span>{f.name}</span>
                        <span style={{ color: increases ? "#991b1b" : "#1d4ed8", fontWeight: 600 }}>
                          {increases ? "+" : ""}{f.value.toFixed(3)} ({increases ? "increases" : "decreases"})
                        </span>
                      </div>
                      <div style={{ height: 8, borderRadius: 999, background: "#f4f4f5", overflow: "hidden" }}>
                        <div
                          style={{
                            width: `${pct}%`,
                            height: "100%",
                            background: increases ? "#991b1b" : "#1d4ed8",
                          }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            ) : (
              <div style={{ padding: 12, borderRadius: 8, background: "#f6f4ef", color: "#52525b", fontSize: 13 }}>
                No explanation stored
              </div>
            )}
          </section>
        ) : null}

        {domain.includes("network") || domain.includes("sentinel") ? (
          <section style={{ padding: 16, borderRadius: 10, border: "1px solid #e4e1d8", background: "#ffffff" }}>
            <div style={{ fontSize: 11, letterSpacing: "0.12em", textTransform: "uppercase", color: "#71717a", marginBottom: 8 }}>
              Sentinel Anomaly Score vs. Threshold
            </div>
            {score !== null && threshold !== null ? (
              <div style={{ display: "grid", gap: 10 }}>
                <div style={{ display: "flex", justifyContent: "space-between", fontSize: 13 }}>
                  <span>Score: <strong>{score.toFixed(4)}</strong></span>
                  <span>Threshold: <strong>{threshold.toFixed(4)}</strong></span>
                </div>
                <div style={{ position: "relative", height: 14, borderRadius: 999, background: "#f4f4f5", overflow: "hidden" }}>
                  <div
                    style={{
                      width: `${Math.min(100, Math.max(0, score * 100))}%`,
                      height: "100%",
                      background: score >= threshold ? "#1d4ed8" : "#71717a",
                    }}
                  />
                  <div
                    title={`Threshold: ${threshold}`}
                    style={{
                      position: "absolute",
                      top: 0,
                      bottom: 0,
                      left: `${Math.min(100, Math.max(0, threshold * 100))}%`,
                      width: 2,
                      background: "#18181b",
                    }}
                  />
                </div>
                <div style={{ fontSize: 12, color: "#52525b" }}>
                  {score >= threshold ? "Score is at or above threshold." : "Score is below threshold."}
                </div>
              </div>
            ) : (
              <div style={{ padding: 12, borderRadius: 8, background: "#f6f4ef", color: "#52525b", fontSize: 13 }}>
                No threshold stored for this incident{score !== null ? ` (score: ${score.toFixed(4)})` : ""}.
              </div>
            )}
          </section>
        ) : null}
      </aside>
    </div>
  );
};
