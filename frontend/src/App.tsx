import { useEffect, useMemo, useState } from "react";
import { api } from "./api";
import type { AuditLogEntry, CaseRecord, IncidentRecord, InvestigatorReport } from "./api";

type TabKey = "workspace" | "incidents" | "audit" | "models";

const badgeStyle = (tone: "high" | "medium" | "low" | "ok" | "warn" | "bad"): React.CSSProperties => {
  const map: Record<string, { bg: string; fg: string; border: string }> = {
    high: { bg: "rgba(239,68,68,0.14)", fg: "#fca5a5", border: "rgba(239,68,68,0.35)" },
    medium: { bg: "rgba(245,158,11,0.14)", fg: "#fcd34d", border: "rgba(245,158,11,0.35)" },
    low: { bg: "rgba(59,130,246,0.14)", fg: "#93c5fd", border: "rgba(59,130,246,0.35)" },
    ok: { bg: "rgba(16,185,129,0.14)", fg: "#6ee7b7", border: "rgba(16,185,129,0.35)" },
    warn: { bg: "rgba(251,191,36,0.14)", fg: "#fde68a", border: "rgba(251,191,36,0.35)" },
    bad: { bg: "rgba(244,63,94,0.16)", fg: "#fda4af", border: "rgba(244,63,94,0.4)" },
  };
  const c = map[tone];
  return {
    display: "inline-flex",
    alignItems: "center",
    gap: 6,
    padding: "3px 9px",
    borderRadius: 999,
    fontSize: 12,
    fontWeight: 600,
    background: c.bg,
    color: c.fg,
    border: `1px solid ${c.border}`,
    textTransform: "uppercase",
    letterSpacing: "0.04em",
  };
};

export function App() {
  const [tab, setTab] = useState<TabKey>("workspace");
  const [apiHealthy, setApiHealthy] = useState<boolean | null>(null);
  const [cases, setCases] = useState<CaseRecord[]>([]);
  const [incidents, setIncidents] = useState<IncidentRecord[]>([]);
  const [selectedCaseId, setSelectedCaseId] = useState<string>("");
  const [report, setReport] = useState<InvestigatorReport | null>(null);
  const [auditLogs, setAuditLogs] = useState<AuditLogEntry[]>([]);

  const [domainFilter, setDomainFilter] = useState<string>("");
  const [riskFilter, setRiskFilter] = useState<string>("");
  const [windowMinutes, setWindowMinutes] = useState<number>(60);

  const [analystId, setAnalystId] = useState<string>("soc-analyst-1");
  const [verdict, setVerdict] = useState<string>("under_review");
  const [reviewNotes, setReviewNotes] = useState<string>("");

  const [actionType, setActionType] = useState<string>("add_case_note");
  const [actionNote, setActionNote] = useState<string>("Verified shared entity in sandbox");
  const [killSwitch, setKillSwitch] = useState<boolean>(false);

  const [busy, setBusy] = useState<boolean>(false);
  const [statusMsg, setStatusMsg] = useState<string>("");
  const [errorMsg, setErrorMsg] = useState<string>("");

  const selectedCase = useMemo(
    () => cases.find((c) => c.case_id === selectedCaseId) || null,
    [cases, selectedCaseId]
  );

  const kpis = useMemo(() => {
    const fraudCount = incidents.filter((i) => i.domain === "fraud").length;
    const netCount = incidents.filter((i) => i.domain === "network").length;
    const highCases = cases.filter((c) => c.severity === "high" || c.severity === "critical").length;
    const blockedCount = auditLogs.filter((l) => !l.allowed).length;
    return { fraudCount, netCount, highCases, blockedCount };
  }, [incidents, cases, auditLogs]);

  async function refreshAll(preferredId?: string) {
    setErrorMsg("");
    try {
      const [healthRes, caseList, incList, logs] = await Promise.all([
        api.health().then(() => true).catch(() => false),
        api.listCases(),
        api.listIncidents(domainFilter || undefined, riskFilter || undefined),
        api.listAuditLogs(),
      ]);
      setApiHealthy(healthRes);
      setCases(caseList);
      setIncidents(incList);
      setAuditLogs(logs);
      const targetId = preferredId || selectedCaseId || caseList[0]?.case_id || "";
      setSelectedCaseId(targetId);
      const found = caseList.find((c) => c.case_id === targetId);
      setReport(found?.latest_report ?? null);
    } catch (err) {
      setApiHealthy(false);
      setErrorMsg(err instanceof Error ? err.message : "Failed to reach FastAPI backend");
    }
  }

  useEffect(() => {
    refreshAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [domainFilter, riskFilter]);

  async function handleCorrelate() {
    setBusy(true);
    setErrorMsg("");
    setStatusMsg("");
    try {
      const res = await api.correlateCases(windowMinutes);
      setStatusMsg(`Correlated ${res.cases_count} case(s) with a ${windowMinutes}m window.`);
      await refreshAll(res.cases[0]?.case_id);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Correlation failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleInvestigate() {
    if (!selectedCaseId) return;
    setBusy(true);
    setErrorMsg("");
    setStatusMsg("");
    try {
      const rep = await api.investigateCase(selectedCaseId);
      setReport(rep);
      setStatusMsg(`Generated cited investigation report for ${selectedCaseId}.`);
      await refreshAll(selectedCaseId);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Investigation failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleReview() {
    if (!selectedCaseId) return;
    setBusy(true);
    setErrorMsg("");
    setStatusMsg("");
    try {
      await api.submitReview(selectedCaseId, analystId, verdict, reviewNotes);
      setStatusMsg(`Recorded review '${verdict}' for ${selectedCaseId}.`);
      setReviewNotes("");
      await refreshAll(selectedCaseId);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Review update failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleActionDecision(approved: boolean) {
    if (!selectedCaseId) return;
    setBusy(true);
    setErrorMsg("");
    setStatusMsg("");
    try {
      const note = approved
        ? actionNote
        : `[REJECTED BY ANALYST] ${actionNote || "Action declined during review"}`;
      const res = await api.runSandboxAction(
        selectedCaseId,
        actionType,
        analystId,
        approved,
        note,
        killSwitch
      );
      setStatusMsg(
        `Decision ${approved ? "APPROVED" : "REJECTED"} -> ${res.action_type}: ${res.result} (verified=${res.verified_result})`
      );
      await refreshAll(selectedCaseId);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Action policy check failed");
    } finally {
      setBusy(false);
    }
  }

  const cardStyle: React.CSSProperties = {
    background: "#111827",
    border: "1px solid #1f2937",
    borderRadius: 12,
    padding: 16,
  };

  const inputStyle: React.CSSProperties = {
    background: "#0b1220",
    color: "#e5e7eb",
    border: "1px solid #334155",
    borderRadius: 8,
    padding: "8px 10px",
    fontSize: 13,
  };

  const btnStyle = (variant: "primary" | "ghost" | "danger" = "ghost"): React.CSSProperties => ({
    padding: "8px 12px",
    borderRadius: 8,
    fontSize: 13,
    fontWeight: 600,
    cursor: busy ? "not-allowed" : "pointer",
    opacity: busy ? 0.6 : 1,
    border:
      variant === "primary"
        ? "1px solid #3b82f6"
        : variant === "danger"
        ? "1px solid rgba(244,63,94,0.5)"
        : "1px solid #334155",
    background:
      variant === "primary"
        ? "#2563eb"
        : variant === "danger"
        ? "rgba(244,63,94,0.16)"
        : "#0f172a",
    color: variant === "danger" ? "#fda4af" : "#f8fafc",
  });

  return (
    <div style={{ minHeight: "100vh", background: "#070b14", color: "#e5e7eb", fontFamily: "Inter, system-ui, sans-serif" }}>
      <header
        style={{
          position: "sticky",
          top: 0,
          zIndex: 10,
          background: "rgba(7,11,20,0.92)",
          backdropFilter: "blur(8px)",
          borderBottom: "1px solid #1e293b",
          padding: "14px 24px",
          display: "flex",
          flexWrap: "wrap",
          gap: 12,
          justifyContent: "space-between",
          alignItems: "center",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
          <div>
            <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
              <h1 style={{ margin: 0, fontSize: 18, letterSpacing: "-0.01em", color: "#f8fafc" }}>NEXSUS v2.0</h1>
              <span style={badgeStyle(apiHealthy ? "ok" : "bad")}>
                {apiHealthy === null ? "Checking" : apiHealthy ? "API Online" : "API Offline"}
              </span>
            </div>
            <div style={{ fontSize: 12, color: "#94a3b8" }}>
              Unified Fraud &amp; Cyber Threat Investigation Console · Synthetic cross-domain links are explicitly labeled
            </div>
          </div>
        </div>

        <div style={{ display: "flex", flexWrap: "wrap", gap: 8, alignItems: "center" }}>
          {(["workspace", "incidents", "audit", "models"] as TabKey[]).map((t) => (
            <button
              key={t}
              onClick={() => setTab(t)}
              style={{
                ...btnStyle(tab === t ? "primary" : "ghost"),
                textTransform: "capitalize",
              }}
            >
              {t === "workspace" ? "Case Workspace" : t === "audit" ? `Audit Log (${auditLogs.length})` : t === "models" ? "Model Eval" : `Incidents (${incidents.length})`}
            </button>
          ))}
          <label style={{ fontSize: 12, color: "#cbd5e1", display: "flex", alignItems: "center", gap: 6 }}>
            Window (m)
            <input
              type="number"
              min={1}
              max={10080}
              value={windowMinutes}
              onChange={(e) => setWindowMinutes(Number(e.target.value) || 60)}
              style={{ ...inputStyle, width: 72 }}
            />
          </label>
          <button style={btnStyle("ghost")} onClick={handleCorrelate}>Correlate</button>
          <button style={btnStyle("ghost")} onClick={() => refreshAll(selectedCaseId)}>Refresh</button>
        </div>
      </header>

      <div style={{ maxWidth: 1360, margin: "0 auto", padding: 20, display: "flex", flexDirection: "column", gap: 16 }}>
        <section style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(210px, 1fr))", gap: 12 }}>
          <div style={cardStyle}>
            <div style={{ fontSize: 12, color: "#94a3b8" }}>Open / Active Cases</div>
            <div style={{ fontSize: 26, fontWeight: 700, marginTop: 4 }}>{cases.length}</div>
            <div style={{ fontSize: 12, color: "#fca5a5", marginTop: 4 }}>{kpis.highCases} high/critical</div>
          </div>
          <div style={cardStyle}>
            <div style={{ fontSize: 12, color: "#94a3b8" }}>FinGraph Incidents</div>
            <div style={{ fontSize: 26, fontWeight: 700, marginTop: 4 }}>{kpis.fraudCount}</div>
            <div style={{ fontSize: 12, color: "#94a3b8", marginTop: 4 }}>Fraud domain</div>
          </div>
          <div style={cardStyle}>
            <div style={{ fontSize: 12, color: "#94a3b8" }}>Sentinel Incidents</div>
            <div style={{ fontSize: 26, fontWeight: 700, marginTop: 4 }}>{kpis.netCount}</div>
            <div style={{ fontSize: 12, color: "#94a3b8", marginTop: 4 }}>Network domain</div>
          </div>
          <div style={cardStyle}>
            <div style={{ fontSize: 12, color: "#94a3b8" }}>Policy Blocks</div>
            <div style={{ fontSize: 26, fontWeight: 700, marginTop: 4 }}>{kpis.blockedCount}</div>
            <div style={{ fontSize: 12, color: "#94a3b8", marginTop: 4 }}>Out of {auditLogs.length} audit events</div>
          </div>
        </section>

        {statusMsg && (
          <div style={{ ...cardStyle, background: "rgba(16,185,129,0.12)", borderColor: "rgba(16,185,129,0.35)", color: "#a7f3d0" }}>
            {statusMsg}
          </div>
        )}
        {errorMsg && (
          <div style={{ ...cardStyle, background: "rgba(244,63,94,0.14)", borderColor: "rgba(244,63,94,0.4)", color: "#fecdd3" }}>
            {errorMsg}
          </div>
        )}

        {tab === "workspace" && (
          <div style={{ display: "grid", gridTemplateColumns: "320px 1fr", gap: 16, alignItems: "start" }}>
            <aside style={cardStyle}>
              <h2 style={{ margin: "0 0 12px", fontSize: 15 }}>Investigation Queue</h2>
              {cases.length === 0 ? (
                <div style={{ fontSize: 13, color: "#94a3b8" }}>No cases yet. Click Correlate to group incidents.</div>
              ) : (
                <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                  {cases.map((c) => {
                    const active = c.case_id === selectedCaseId;
                    return (
                      <div
                        key={c.case_id}
                        onClick={() => {
                          setSelectedCaseId(c.case_id);
                          setReport(c.latest_report ?? null);
                        }}
                        style={{
                          padding: 12,
                          borderRadius: 10,
                          cursor: "pointer",
                          border: active ? "1px solid #3b82f6" : "1px solid #1f2937",
                          background: active ? "rgba(37,99,235,0.14)" : "#0b1220",
                        }}
                      >
                        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                          <strong>{c.case_id}</strong>
                          <span style={badgeStyle(c.severity === "high" || c.severity === "critical" ? "high" : "medium")}>
                            {c.severity}
                          </span>
                        </div>
                        <div style={{ fontSize: 12, color: "#cbd5e1", marginTop: 6 }}>Status: {c.status}</div>
                        <div style={{ fontSize: 12, color: "#94a3b8", marginTop: 2 }}>
                          Events: {c.incident_ids.join(", ")}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </aside>

            <main style={{ display: "flex", flexDirection: "column", gap: 16 }}>
              {selectedCase ? (
                <>
                  <section style={cardStyle}>
                    <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", gap: 10 }}>
                      <div>
                        <h2 style={{ margin: 0, fontSize: 18 }}>{selectedCase.case_id}</h2>
                        <div style={{ fontSize: 13, color: "#94a3b8", marginTop: 4 }}>
                          Rule: <code>{selectedCase.correlation_rule}</code> · Window: {selectedCase.window_minutes}m · Status:{" "}
                          <strong>{selectedCase.status}</strong>
                        </div>
                      </div>
                      <button style={btnStyle("primary")} onClick={handleInvestigate}>
                        Run Bounded AI Investigator
                      </button>
                    </div>

                    <div style={{ marginTop: 14, background: "#0b1220", border: "1px solid #1e293b", borderRadius: 10, padding: 12 }}>
                      <div style={{ fontSize: 12, color: "#94a3b8", marginBottom: 8 }}>
                        Entity Correlation Graph (Synthetic links are exploration aids, not proof of wrongdoing)
                      </div>
                      <svg viewBox="0 0 680 170" style={{ width: "100%", height: 160, display: "block" }}>
                        {selectedCase.shared_entities.map((ent, idx) => {
                          const x = 340;
                          const y = 85;
                          const leftX = 120;
                          const rightX = 560;
                          const y1 = 45 + (idx % 2) * 70;
                          return (
                            <g key={`${ent.canonical_value}-${idx}`}>
                              <line
                                x1={leftX}
                                y1={y1}
                                x2={x}
                                y2={y}
                                stroke={ent.is_synthetic ? "#f59e0b" : "#60a5fa"}
                                strokeDasharray={ent.is_synthetic ? "6 4" : undefined}
                                strokeWidth={2}
                              />
                              <line
                                x1={x}
                                y1={y}
                                x2={rightX}
                                y2={y1}
                                stroke={ent.is_synthetic ? "#f59e0b" : "#60a5fa"}
                                strokeDasharray={ent.is_synthetic ? "6 4" : undefined}
                                strokeWidth={2}
                              />
                              <rect x={x - 75} y={y - 22} width={150} height={44} rx={10} fill="#1e293b" stroke="#f59e0b" />
                              <text x={x} y={y - 3} textAnchor="middle" fill="#fde68a" fontSize="12" fontWeight="700">
                                {ent.entity_type}: {ent.canonical_value}
                              </text>
                              <text x={x} y={y + 14} textAnchor="middle" fill="#cbd5e1" fontSize="10">
                                {ent.is_synthetic ? "SYNTHETIC LINK" : "DIRECT LINK"}
                              </text>
                            </g>
                          );
                        })}
                        <rect x={35} y={58} width={170} height={54} rx={10} fill="#0f172a" stroke="#3b82f6" />
                        <text x={120} y={82} textAnchor="middle" fill="#93c5fd" fontSize="12" fontWeight="600">
                          FinGraph Events
                        </text>
                        <text x={120} y={100} textAnchor="middle" fill="#94a3b8" fontSize="10">
                          {selectedCase.incident_ids[0] || "fraud"}
                        </text>

                        <rect x={475} y={58} width={170} height={54} rx={10} fill="#0f172a" stroke="#10b981" />
                        <text x={560} y={82} textAnchor="middle" fill="#6ee7b7" fontSize="12" fontWeight="600">
                          Sentinel Events
                        </text>
                        <text x={560} y={100} textAnchor="middle" fill="#94a3b8" fontSize="10">
                          {selectedCase.incident_ids[1] || "network"}
                        </text>
                      </svg>
                    </div>
                  </section>

                  <section style={cardStyle}>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
                      <h3 style={{ margin: 0, fontSize: 16 }}>AI Investigator Report</h3>
                      {report && (
                        <span style={badgeStyle(report.action_requires_human_approval ? "warn" : "ok")}>
                          {report.action_requires_human_approval ? "Human Approval Required" : "Advisory Only"}
                        </span>
                      )}
                    </div>
                    {report ? (
                      <div style={{ display: "flex", flexDirection: "column", gap: 10, fontSize: 13 }}>
                        <p style={{ margin: 0, lineHeight: 1.5 }}>{report.executive_summary}</p>
                        <div>
                          <strong style={{ color: "#93c5fd" }}>Observed Evidence</strong>
                          <ul style={{ margin: "6px 0 0", paddingLeft: 18 }}>
                            {report.observed_evidence.map((ev, i) => (
                              <li key={i}>
                                {ev.claim} <code>[{ev.evidence_refs.join(", ")}]</code>
                              </li>
                            ))}
                          </ul>
                        </div>
                        <div>
                          <strong style={{ color: "#fcd34d" }}>Missing Information &amp; Caveats</strong>
                          <ul style={{ margin: "6px 0 0", paddingLeft: 18 }}>
                            {report.missing_information.map((m, i) => (
                              <li key={i}>{m}</li>
                            ))}
                          </ul>
                        </div>
                      </div>
                    ) : (
                      <div style={{ fontSize: 13, color: "#94a3b8" }}>
                        Click &ldquo;Run Bounded AI Investigator&rdquo; to generate a cited report from stored evidence.
                      </div>
                    )}
                  </section>

                  <section style={cardStyle}>
                    <h3 style={{ margin: "0 0 12px", fontSize: 16 }}>Analyst Review &amp; Policy-Gated Actions</h3>
                    <div style={{ display: "flex", flexWrap: "wrap", gap: 8, marginBottom: 14 }}>
                      <input value={analystId} onChange={(e) => setAnalystId(e.target.value)} placeholder="Analyst ID" style={inputStyle} />
                      <select value={verdict} onChange={(e) => setVerdict(e.target.value)} style={inputStyle}>
                        <option value="under_review">under_review</option>
                        <option value="confirmed">confirmed</option>
                        <option value="dismissed">dismissed</option>
                        <option value="escalated">escalated</option>
                      </select>
                      <input
                        value={reviewNotes}
                        onChange={(e) => setReviewNotes(e.target.value)}
                        placeholder="Verdict notes..."
                        style={{ ...inputStyle, minWidth: 220 }}
                      />
                      <button style={btnStyle("primary")} onClick={handleReview}>Submit Verdict</button>
                    </div>

                    <div style={{ display: "flex", flexWrap: "wrap", gap: 8, alignItems: "center" }}>
                      <select value={actionType} onChange={(e) => setActionType(e.target.value)} style={inputStyle}>
                        <option value="add_case_note">add_case_note (low-impact sandbox)</option>
                        <option value="set_case_status_under_review">set_case_status_under_review (low-impact)</option>
                        <option value="block_ip">block_ip (high-impact — blocked outside LLM)</option>
                      </select>
                      <input
                        value={actionNote}
                        onChange={(e) => setActionNote(e.target.value)}
                        placeholder="Action justification / note..."
                        style={{ ...inputStyle, minWidth: 220 }}
                      />
                      <label style={{ fontSize: 12, color: "#fca5a5", display: "flex", alignItems: "center", gap: 6 }}>
                        <input type="checkbox" checked={killSwitch} onChange={(e) => setKillSwitch(e.target.checked)} />
                        Kill Switch
                      </label>
                      <button style={btnStyle("primary")} onClick={() => handleActionDecision(true)}>
                        Approve &amp; Verify
                      </button>
                      <button style={btnStyle("danger")} onClick={() => handleActionDecision(false)}>
                        Reject (Audit Log)
                      </button>
                    </div>
                  </section>
                </>
              ) : (
                <div style={cardStyle}>Select a case from the queue to inspect evidence and run actions.</div>
              )}
            </main>
          </div>
        )}

        {tab === "incidents" && (
          <section style={cardStyle}>
            <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", gap: 10, marginBottom: 12 }}>
              <h2 style={{ margin: 0, fontSize: 16 }}>Incident Store</h2>
              <div style={{ display: "flex", gap: 8 }}>
                <select value={domainFilter} onChange={(e) => setDomainFilter(e.target.value)} style={inputStyle}>
                  <option value="">All domains</option>
                  <option value="fraud">fraud</option>
                  <option value="network">network</option>
                </select>
                <select value={riskFilter} onChange={(e) => setRiskFilter(e.target.value)} style={inputStyle}>
                  <option value="">All risk levels</option>
                  <option value="low">low</option>
                  <option value="medium">medium</option>
                  <option value="high">high</option>
                  <option value="critical">critical</option>
                </select>
              </div>
            </div>
            <div style={{ overflowX: "auto" }}>
              <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
                <thead>
                  <tr style={{ textAlign: "left", borderBottom: "1px solid #1f2937", color: "#94a3b8" }}>
                    <th style={{ padding: 8 }}>ID</th>
                    <th style={{ padding: 8 }}>Domain</th>
                    <th style={{ padding: 8 }}>Type</th>
                    <th style={{ padding: 8 }}>Score</th>
                    <th style={{ padding: 8 }}>Risk</th>
                    <th style={{ padding: 8 }}>Model</th>
                    <th style={{ padding: 8 }}>Dataset</th>
                  </tr>
                </thead>
                <tbody>
                  {incidents.map((inc) => (
                    <tr key={inc.event_id} style={{ borderBottom: "1px solid #151e2e" }}>
                      <td style={{ padding: 8 }}><code>{inc.event_id}</code></td>
                      <td style={{ padding: 8 }}>{inc.domain}</td>
                      <td style={{ padding: 8 }}>{inc.event_type}</td>
                      <td style={{ padding: 8 }}>{inc.score.toFixed(2)}</td>
                      <td style={{ padding: 8 }}>
                        <span style={badgeStyle(inc.risk_level === "high" || inc.risk_level === "critical" ? "high" : "low")}>
                          {inc.risk_level}
                        </span>
                      </td>
                      <td style={{ padding: 8 }}>{inc.model_name} ({inc.model_version})</td>
                      <td style={{ padding: 8 }}>{inc.dataset_id}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        )}

        {tab === "audit" && (
          <section style={cardStyle}>
            <h2 style={{ margin: "0 0 12px", fontSize: 16 }}>Policy &amp; Action Audit Trail</h2>
            {auditLogs.length === 0 ? (
              <div style={{ fontSize: 13, color: "#94a3b8" }}>No audit events recorded yet.</div>
            ) : (
              <div style={{ overflowX: "auto" }}>
                <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
                  <thead>
                    <tr style={{ textAlign: "left", borderBottom: "1px solid #1f2937", color: "#94a3b8" }}>
                      <th style={{ padding: 8 }}>Case</th>
                      <th style={{ padding: 8 }}>Action</th>
                      <th style={{ padding: 8 }}>Risk Tier</th>
                      <th style={{ padding: 8 }}>Allowed</th>
                      <th style={{ padding: 8 }}>Verified</th>
                      <th style={{ padding: 8 }}>Reason</th>
                    </tr>
                  </thead>
                  <tbody>
                    {auditLogs.map((log, i) => (
                      <tr key={i} style={{ borderBottom: "1px solid #151e2e" }}>
                        <td style={{ padding: 8 }}><code>{log.case_id}</code></td>
                        <td style={{ padding: 8 }}><code>{log.action_type}</code></td>
                        <td style={{ padding: 8 }}>{log.risk_level}</td>
                        <td style={{ padding: 8 }}>
                          <span style={badgeStyle(log.allowed ? "ok" : "bad")}>{log.allowed ? "Allowed" : "Blocked"}</span>
                        </td>
                        <td style={{ padding: 8 }}>{String(log.verified_result)}</td>
                        <td style={{ padding: 8 }}>{log.reason}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        )}

        {tab === "models" && (
          <section style={cardStyle}>
            <h2 style={{ margin: "0 0 8px", fontSize: 16 }}>Model Evaluation &amp; Ablation Ledger</h2>
            <p style={{ margin: "0 0 12px", fontSize: 13, color: "#94a3b8" }}>
              Per blueprint discipline, metrics are only populated from executed runs on held-out splits—never pre-filled.
            </p>
            <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
              <thead>
                <tr style={{ textAlign: "left", borderBottom: "1px solid #1f2937", color: "#94a3b8" }}>
                  <th style={{ padding: 8 }}>Component</th>
                  <th style={{ padding: 8 }}>Baseline / Candidate</th>
                  <th style={{ padding: 8 }}>Status</th>
                  <th style={{ padding: 8 }}>Primary Metric</th>
                </tr>
              </thead>
              <tbody>
                <tr style={{ borderBottom: "1px solid #151e2e" }}>
                  <td style={{ padding: 8 }}>FinGraph</td>
                  <td style={{ padding: 8 }}>Rules vs. LogReg/Tree vs. LightGBM + SHAP</td>
                  <td style={{ padding: 8 }}><span style={badgeStyle("warn")}>Pending Offline Run</span></td>
                  <td style={{ padding: 8 }}>PR-AUC / Precision@K</td>
                </tr>
                <tr style={{ borderBottom: "1px solid #151e2e" }}>
                  <td style={{ padding: 8 }}>Sentinel</td>
                  <td style={{ padding: 8 }}>Classifier + Isolation Forest vs. PyTorch Autoencoder</td>
                  <td style={{ padding: 8 }}><span style={badgeStyle("warn")}>Pending Offline Run</span></td>
                  <td style={{ padding: 8 }}>Macro-F1 / Recall@FPR</td>
                </tr>
                <tr>
                  <td style={{ padding: 8 }}>Correlation</td>
                  <td style={{ padding: 8 }}>Entity-only vs. Entity + Time Window</td>
                  <td style={{ padding: 8 }}><span style={badgeStyle("ok")}>Engine Active</span></td>
                  <td style={{ padding: 8 }}>Link F1 (scenario script)</td>
                </tr>
              </tbody>
            </table>
          </section>
        )}
      </div>
    </div>
  );
}

export default App;
