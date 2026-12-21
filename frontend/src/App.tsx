import { Gate2Panel } from "./components/Gate2Panel";
import { useEffect, useMemo, useState } from "react";
import { api } from "./api";
import type { AuditLogEntry, CaseRecord, IncidentRecord, InvestigatorReport } from "./api";
import { CaseGraphPanel } from "./components/CaseGraphPanel";
import { IncidentDetailDrawer, type IncidentDetailLike } from "./components/IncidentDetailDrawer";
import { InvestigatorReportPanel, type InvestigatorReportLike } from "./components/InvestigatorReportPanel";
import { PolicyConfirmDialog, PolicyToast, type PolicyToastState } from "./components/PolicyActionToast";


type TabKey = "overview" | "workspace" | "incidents" | "audit" | "models";

const API_BASE =
  (import.meta as { env?: Record<string, string> }).env?.VITE_API_BASE_URL ||
  "http://127.0.0.1:8000";

const pillStyle = (tone: "high" | "medium" | "ok" | "warn" | "bad" | "ink"): React.CSSProperties => {
  const map: Record<string, { bg: string; fg: string; border: string }> = {
    high: { bg: "#fef2f2", fg: "#991b1b", border: "#fecaca" },
    medium: { bg: "#fffbeb", fg: "#92400e", border: "#fde68a" },
    ok: { bg: "#ecfdf5", fg: "#065f46", border: "#a7f3d0" },
    warn: { bg: "#fffbeb", fg: "#92400e", border: "#fde68a" },
    bad: { bg: "#fef2f2", fg: "#991b1b", border: "#fca5a5" },
    ink: { bg: "#18181b", fg: "#f6f4ef", border: "#18181b" },
  };
  const c = map[tone];
  return {
    display: "inline-flex",
    alignItems: "center",
    gap: 6,
    padding: "4px 10px",
    borderRadius: 999,
    fontSize: 11,
    fontWeight: 600,
    background: c.bg,
    color: c.fg,
    border: `1px solid ${c.border}`,
    letterSpacing: "0.06em",
    textTransform: "uppercase",
  };
};

const card: React.CSSProperties = {
  background: "#ffffff",
  border: "1px solid #e4e1d8",
  borderRadius: 12,
  padding: 24,
};

function formatEvidenceLine(line: string): string {
  return line.replace(/\['([^']+)',\s*'([^']+)'\]/g, "$1, $2");
}

function HeroPlate() {
  return (
    <svg
      viewBox="0 0 720 420"
      role="img"
      aria-label="Editorial diagram of NEXSUS connecting FinGraph and Sentinel through correlation and policy gates"
      style={{ width: "100%", height: "auto", display: "block", borderRadius: 12 }}
    >
      <rect x="0" y="0" width="720" height="420" fill="#ebe7de" />
      <circle className="plate-ring" cx="560" cy="210" r="145" fill="#18181b" opacity="0.06" />
      <line x1="72" y1="74" x2="648" y2="74" stroke="#18181b" strokeOpacity="0.16" />
      <text x="72" y="56" fill="#52525b" fontSize="11" letterSpacing="2">PLATE 01 — SYSTEM ARCHITECTURE</text>

      <rect x="72" y="112" width="180" height="84" rx="8" fill="#ffffff" stroke="#d4d0c5" />
      <text x="92" y="142" fill="#52525b" fontSize="10" letterSpacing="1.5">01 · FIN-GRAPH</text>
      <text x="92" y="168" fill="#18181b" fontSize="16" fontFamily="Georgia, serif">Payment Risk ML</text>

      <rect x="72" y="224" width="180" height="84" rx="8" fill="#ffffff" stroke="#d4d0c5" />
      <text x="92" y="254" fill="#52525b" fontSize="10" letterSpacing="1.5">02 · SENTINEL</text>
      <text x="92" y="280" fill="#18181b" fontSize="16" fontFamily="Georgia, serif">Flow Anomalies</text>

      <path d="M252 154 L322 210 L252 266" fill="none" stroke="#18181b" strokeWidth="1.5" className="plate-flow" />
      <rect x="322" y="162" width="176" height="96" rx="8" fill="#18181b" />
      <text x="342" y="196" fill="#d4d0c5" fontSize="10" letterSpacing="1.5">03 · CORRELATION</text>
      <text x="342" y="224" fill="#ffffff" fontSize="15" fontFamily="Georgia, serif">Entity + Window</text>

      <line className="plate-flow" x1="498" y1="210" x2="538" y2="210" stroke="#18181b" strokeWidth="1.8" />
      <rect x="538" y="112" width="110" height="84" rx="8" fill="#ffffff" stroke="#d4d0c5" />
      <text x="552" y="144" fill="#52525b" fontSize="10" letterSpacing="1.2">04 · BRIEF</text>
      <text x="552" y="168" fill="#18181b" fontSize="14" fontFamily="Georgia, serif">Cited AI</text>

      <rect x="538" y="224" width="110" height="84" rx="8" fill="#ffffff" stroke="#d4d0c5" />
      <text x="552" y="256" fill="#52525b" fontSize="10" letterSpacing="1.2">05 · GATE</text>
      <text x="552" y="280" fill="#18181b" fontSize="14" fontFamily="Georgia, serif">Audit Log</text>

      <circle className="plate-dot" cx="80" cy="372" r="4" fill="#065f46" />
      <text x="94" y="376" fill="#52525b" fontSize="12">Synthetic cross-domain links are labeled; enforcement happens outside the model.</text>
    </svg>
  );
}

async function postCaseAction(
  caseId: string,
  payload: {
    action_type: string;
    decision: "approve" | "reject";
    analyst_id: string;
    reason: string;
    kill_switch: boolean;
  }
): Promise<{ allowed?: boolean; status?: string }> {
  const res = await fetch(`${API_BASE}/cases/${encodeURIComponent(caseId)}/actions`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API ${res.status}: ${text || res.statusText}`);
  }
  return res.json();
}

export function App() {
  const [tab, setTab] = useState<TabKey>("overview");
  const [scrollY, setScrollY] = useState(0);
  useEffect(() => {
    const onScroll = () => setScrollY(window.scrollY || 0);
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);
  const [apiHealthy, setApiHealthy] = useState<boolean | null>(null);
  const [cases, setCases] = useState<CaseRecord[]>([]);
  const [incidents, setIncidents] = useState<IncidentRecord[]>([]);
  const [selectedCaseId, setSelectedCaseId] = useState<string>("");
  const [selectedIncident, setSelectedIncident] = useState<IncidentDetailLike | null>(null);
  const [report, setReport] = useState<InvestigatorReport | null>(null);
  const [auditLogs, setAuditLogs] = useState<AuditLogEntry[]>([]);
  const [modelMetrics, setModelMetrics] = useState<Record<string, unknown> | null>(null);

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
  const [confirmApproveOpen, setConfirmApproveOpen] = useState<boolean>(false);
  const [policyToast, setPolicyToast] = useState<PolicyToastState | null>(null);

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

      fetch(`${API_BASE}/models/metrics`)
        .then((r) => (r.ok ? r.json() : null))
        .then((data) => {
          if (data?.artifacts) setModelMetrics(data.artifacts);
        })
        .catch(() => {});
    } catch (err) {
      setApiHealthy(false);
      setErrorMsg(err instanceof Error ? err.message : "Failed to reach FastAPI backend");
    }
  }

  useEffect(() => {
    const targets = Array.from(document.querySelectorAll(".reveal-section"));
    if (!targets.length) return;
    if (typeof IntersectionObserver === "undefined") {
      targets.forEach((el) => el.classList.add("is-visible"));
      return;
    }
    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            io.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.12, rootMargin: "0px 0px -24px 0px" }
    );
    targets.forEach((el) => io.observe(el));
    return () => io.disconnect();
  }, [tab]);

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
      setTab("workspace");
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
      setStatusMsg(`Generated bounded investigator summary for ${selectedCaseId}.`);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Investigation failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleReviewSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedCaseId) return;
    setBusy(true);
    setErrorMsg("");
    setStatusMsg("");
    try {
      await api.submitReview(selectedCaseId, analystId, verdict, reviewNotes);
      setStatusMsg(`Saved review verdict "${verdict}" for ${selectedCaseId}.`);
      await refreshAll(selectedCaseId);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Review submission failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleAction(decision: "approve" | "reject") {
    if (!selectedCaseId) return;
    setBusy(true);
    setErrorMsg("");
    setStatusMsg("");
    try {
      const res = await postCaseAction(selectedCaseId, {
        action_type: actionType,
        decision,
        analyst_id: analystId,
        reason: actionNote,
        kill_switch: killSwitch,
      });
      const anyRes = res as { allowed?: boolean; status?: string; reason?: string; verification?: string; verification_result?: string };
      const verif = anyRes.verification ?? anyRes.verification_result;
      if (res.allowed !== false) {
        const msg = `Action "${actionType}" processed and logged.`;
        setStatusMsg(msg);
        setPolicyToast({ kind: "allowed", title: "Action Allowed", detail: msg, verification: verif });
      } else {
        const reasonText = anyRes.reason || anyRes.status || "Blocked by deterministic policy gate.";
        const msg = `Action "${actionType}" BLOCKED by policy.`;
        setStatusMsg(msg);
        setPolicyToast({ kind: "blocked", title: "Blocked by Policy", detail: reasonText });
      }
      await refreshAll(selectedCaseId);
    } catch (err) {
      const detail = err instanceof Error ? err.message : "Action failed";
      setErrorMsg(detail);
      setPolicyToast({ kind: "error", title: "Action Error", detail });
    } finally {
      setBusy(false);
    }
  }

  const navItems: { id: TabKey; label: string; count?: number }[] = [
    { id: "overview", label: "About" },
    { id: "workspace", label: "Cases", count: cases.length },
    { id: "incidents", label: "Incidents", count: incidents.length },
    { id: "audit", label: "Audit", count: auditLogs.length },
    { id: "models", label: "Benchmarks" },
  ];


  return (
    <>
      <div className="exhibit-curtain" aria-hidden="true">
        <div style={{ fontSize: 11, letterSpacing: "0.24em", textTransform: "uppercase", color: "#a1a1aa" }}>Exhibition v2.0</div>
        <div className="editorial-serif" style={{ fontSize: 44, letterSpacing: "0.04em" }}>NEXSUS</div>
      </div>
      <div style={{ width: "100%", minHeight: "100vh", background: "#f6f4ef", color: "#18181b" }}>
      <header style={{ width: "100%", background: "#f6f4ef", borderBottom: "1px solid #e4e1d8", position: "sticky", top: 0, zIndex: 20 }}>
        <div style={{ maxWidth: 1160, margin: "0 auto", padding: "16px 28px", display: "flex", flexWrap: "wrap", gap: 16, alignItems: "center", justifyContent: "space-between" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            <button
              onClick={() => setTab("overview")}
              className="editorial-serif"
              style={{ background: "none", border: "none", padding: 0, cursor: "pointer", fontSize: 22, color: "#18181b", letterSpacing: "0.02em" }}
            >
              NEXSUS
            </button>
            <span style={pillStyle(apiHealthy ? "ok" : "bad")}>{apiHealthy ? "Live API" : "Offline"}</span>
          </div>

          <nav style={{ display: "flex", flexWrap: "wrap", gap: 8, alignItems: "center" }}>
            {navItems.map((item) => {
              const active = tab === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => setTab(item.id)}
                  style={{
                    padding: "7px 14px",
                    borderRadius: 999,
                    border: active ? "1px solid #18181b" : "1px solid transparent",
                    background: active ? "#18181b" : "transparent",
                    color: active ? "#f6f4ef" : "#3f3f46",
                    fontWeight: 500,
                    fontSize: 13,
                    cursor: "pointer",
                  }}
                >
                  {item.label}
                  {typeof item.count === "number" ? ` · ${item.count}` : ""}
                </button>
              );
            })}
            <label style={{ fontSize: 12, color: "#52525b", marginLeft: 8 }}>
              Window{" "}
              <input
                type="number"
                value={windowMinutes}
                onChange={(e) => setWindowMinutes(Number(e.target.value) || 60)}
                style={{ width: 54, padding: "5px 7px", borderRadius: 8, border: "1px solid #d4d0c5", background: "#ffffff", color: "#18181b" }}
              />
            </label>
            <button className="editorial-btn" onClick={handleCorrelate} disabled={busy} style={{ padding: "7px 13px", borderRadius: 999, border: "1px solid #d4d0c5", background: "#ffffff", color: "#18181b", cursor: "pointer", fontSize: 13 }}>
              Correlate
            </button>
            <button onClick={() => refreshAll()} disabled={busy} style={{ padding: "7px 13px", borderRadius: 999, border: "1px solid #d4d0c5", background: "transparent", color: "#3f3f46", cursor: "pointer", fontSize: 13 }}>
              Refresh
            </button>
          </nav>
        </div>
      </header>

      <main style={{ maxWidth: 1160, margin: "0 auto", padding: "56px 28px 96px" }}>
        {statusMsg && <div style={{ ...card, marginBottom: 24, background: "#ecfdf5", borderColor: "#a7f3d0", color: "#065f46", padding: "12px 18px" }}>{statusMsg}</div>}
        {errorMsg && <div style={{ ...card, marginBottom: 24, background: "#fef2f2", borderColor: "#fecaca", color: "#991b1b", padding: "12px 18px" }}>{errorMsg}</div>}

        {tab === "overview" && (
          <div className="anim-rise" style={{ display: "grid", gap: 64 }}>
            <section style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(340px, 1fr))", gap: 40, alignItems: "center" }}>
              <div>
                <div style={{ fontSize: 11, letterSpacing: "0.18em", textTransform: "uppercase", color: "#71717a", marginBottom: 14 }}>
                  Exhibition & Investigation System · v2.0
                </div>
                <span className="mask-wrap"><h1 className="editorial-serif" style={{ margin: "0 0 18px", fontSize: 64, lineHeight: 1.0, fontWeight: 400, color: "#18181b" }}><span className="mask-line mask-delay-1">NEXSUS</span></h1></span>
                <p style={{ margin: "0 0 28px", fontSize: 18, lineHeight: 1.65, color: "#3f3f46", maxWidth: 480 }}>
                  An investigation platform that brings financial fraud alerts and network anomalies into one calm workspace—with cited summaries, explicit synthetic-link labels, and human-gated actions.
                </p>
                <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
                  <button onClick={() => setTab("workspace")} style={{ padding: "12px 22px", borderRadius: 999, border: "none", background: "#18181b", color: "#f6f4ef", fontWeight: 600, fontSize: 14, cursor: "pointer" }}>
                    Enter Case Workspace
                  </button>
                  <button onClick={() => setTab("models")} style={{ padding: "12px 22px", borderRadius: 999, border: "1px solid #d4d0c5", background: "#ffffff", color: "#18181b", fontWeight: 500, fontSize: 14, cursor: "pointer" }}>
                    Read Benchmarks
                  </button>
                </div>
              </div>
              <div className="plate-frame" style={{ transform: `translateY(${Math.min(scrollY * 0.08, 28)}px)` }}><HeroPlate /></div>
            </section>

            <section className="anim-rise anim-rise-2" style={{ borderTop: "1px solid #e4e1d8", paddingTop: 40, display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: 24 }}>
              <div><div style={{ fontSize: 11, letterSpacing: "0.12em", textTransform: "uppercase", color: "#71717a" }}>Cases</div><div className="editorial-serif" style={{ fontSize: 38, marginTop: 6 }}>{cases.length}</div><div style={{ fontSize: 13, color: "#52525b" }}>{kpis.highCases} high or critical</div></div>
              <div><div style={{ fontSize: 11, letterSpacing: "0.12em", textTransform: "uppercase", color: "#71717a" }}>FinGraph</div><div className="editorial-serif" style={{ fontSize: 38, marginTop: 6 }}>{kpis.fraudCount}</div><div style={{ fontSize: 13, color: "#52525b" }}>Payment risk alerts</div></div>
              <div><div style={{ fontSize: 11, letterSpacing: "0.12em", textTransform: "uppercase", color: "#71717a" }}>Sentinel</div><div className="editorial-serif" style={{ fontSize: 38, marginTop: 6 }}>{kpis.netCount}</div><div style={{ fontSize: 13, color: "#52525b" }}>Network flow alerts</div></div>
              <div><div style={{ fontSize: 11, letterSpacing: "0.12em", textTransform: "uppercase", color: "#71717a" }}>Policy Blocks</div><div className="editorial-serif" style={{ fontSize: 38, marginTop: 6 }}>{kpis.blockedCount}</div><div style={{ fontSize: 13, color: "#52525b" }}>Of {auditLogs.length} audit events</div></div>
            </section>

            <section className="anim-rise anim-rise-3" style={{ borderTop: "1px solid #e4e1d8", paddingTop: 40 }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", flexWrap: "wrap", gap: 12, marginBottom: 24 }}>
                <h2 className="editorial-serif" style={{ margin: 0, fontSize: 30, fontWeight: 400 }}>What Each Part Does</h2>
                <span style={{ fontSize: 13, color: "#71717a" }}>Separated by responsibility so no single layer overreaches</span>
              </div>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))", gap: 20 }}>
                <div className="editorial-card" style={card}><div style={{ fontSize: 11, letterSpacing: "0.14em", color: "#71717a" }}>01 · DETECT</div><h3 className="editorial-serif" style={{ margin: "8px 0 8px", fontSize: 21, fontWeight: 400 }}>FinGraph & Sentinel</h3><p style={{ margin: 0, color: "#52525b", fontSize: 14, lineHeight: 1.6 }}>Scores payment anomalies and network flow deviations independently before any case is formed.</p></div>
                <div className="editorial-card" style={card}><div style={{ fontSize: 11, letterSpacing: "0.14em", color: "#71717a" }}>02 · CORRELATE</div><h3 className="editorial-serif" style={{ margin: "8px 0 8px", fontSize: 21, fontWeight: 400 }}>Entity & Time Graph</h3><p style={{ margin: 0, color: "#52525b", fontSize: 14, lineHeight: 1.6 }}>Clusters related alerts sharing an entity inside a configurable window; demo cross-domain links are tagged synthetic.</p></div>
                <div className="editorial-card" style={card}><div style={{ fontSize: 11, letterSpacing: "0.14em", color: "#71717a" }}>03 · GOVERN</div><h3 className="editorial-serif" style={{ margin: "8px 0 8px", fontSize: 21, fontWeight: 400 }}>Investigator & Policy</h3><p style={{ margin: 0, color: "#52525b", fontSize: 14, lineHeight: 1.6 }}>Summarizes only cited evidence; deterministic backend rules gate high-impact actions and record every decision.</p></div>
              </div>
            </section>
          </div>
        )}

        {tab === "workspace" && (
          <div style={{ display: "grid", gridTemplateColumns: "290px 1fr", gap: 24, alignItems: "start" }}>
            <aside className="editorial-card" style={card}>
              <h2 className="editorial-serif" style={{ margin: "0 0 6px", fontSize: 20, fontWeight: 400 }}>Case Queue</h2>
              <p style={{ margin: "0 0 16px", color: "#71717a", fontSize: 12 }}>Select a case to inspect links, evidence, and policy actions.</p>
              <div style={{ display: "grid", gap: 10 }}>
                {cases.map((c) => {
                  const active = c.case_id === selectedCaseId;
                  return (
                    <button
                      key={c.case_id}
                      onClick={() => {
                        setSelectedCaseId(c.case_id);
                        setReport(c.latest_report ?? null);
                      }}
                      style={{
                        textAlign: "left",
                        padding: 14,
                        borderRadius: 10,
                        border: active ? "1.5px solid #18181b" : "1px solid #e4e1d8",
                        background: active ? "#f6f4ef" : "#ffffff",
                        color: "#18181b",
                        cursor: "pointer",
                      }}
                    >
                      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                        <strong>{c.case_id}</strong>
                        <span style={pillStyle(c.severity === "high" || c.severity === "critical" ? "high" : "medium")}>{c.severity}</span>
                      </div>
                      <div style={{ fontSize: 12, color: "#71717a", marginTop: 6 }}>Status: {c.status}</div>
                      <div style={{ fontSize: 12, color: "#3f3f46", marginTop: 2 }}>Events: {(c.incident_ids || []).join(", ")}</div>
                    </button>
                  );
                })}
              </div>
            </aside>

            <div style={{ display: "grid", gap: 20 }}>
              {selectedCase ? (
                <>
                  <section className="editorial-card" style={card}>
                    <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 12, alignItems: "center" }}>
                      <div>
                        <h2 className="editorial-serif" style={{ margin: 0, fontSize: 28, fontWeight: 400 }}>{selectedCase.case_id}</h2>
                        <div style={{ color: "#71717a", fontSize: 13, marginTop: 4 }}>
                          Rule: {selectedCase.correlation_rule} · Status: {selectedCase.status}
                        </div>
                      </div>
                      <button className="editorial-btn" onClick={handleInvestigate} disabled={busy} style={{ padding: "9px 18px", borderRadius: 999, border: "none", background: "#18181b", color: "#f6f4ef", fontWeight: 600, cursor: "pointer" }}>
                        Run Bounded Investigator
                      </button>
                    </div>

                    <CaseGraphPanel selectedCase={selectedCase} incidents={incidents} windowMinutes={windowMinutes} />
                  </section>

                  <InvestigatorReportPanel
  report={report as InvestigatorReportLike | null}
  busy={busy}
  cardStyle={card}
  formatEvidenceLine={formatEvidenceLine}
  pillStyle={pillStyle}
/>

                  <section className="editorial-card" style={card}>
                    <h3 className="editorial-serif" style={{ margin: "0 0 4px", fontSize: 22, fontWeight: 400 }}>Analyst Review & Policy-Gated Actions</h3>
                    <p style={{ margin: "0 0 14px", color: "#71717a", fontSize: 13 }}>
                      Policy checks run in deterministic backend code outside the LLM. High-impact actions are blocked by default.
                    </p>
                    <form onSubmit={handleReviewSubmit} style={{ display: "flex", flexWrap: "wrap", gap: 10, marginBottom: 14 }}>
                      <input value={analystId} onChange={(e) => setAnalystId(e.target.value)} placeholder="Analyst ID" style={{ padding: "8px 12px", borderRadius: 8, border: "1px solid #d4d0c5", background: "#fff" }} />
                      <select value={verdict} onChange={(e) => setVerdict(e.target.value)} style={{ padding: "8px 12px", borderRadius: 8, border: "1px solid #d4d0c5", background: "#fff" }}>
                        <option value="under_review">under_review</option>
                        <option value="confirmed_incident">confirmed_incident</option>
                        <option value="false_positive">false_positive</option>
                      </select>
                      <input value={reviewNotes} onChange={(e) => setReviewNotes(e.target.value)} placeholder="Verdict notes..." style={{ flex: 1, minWidth: 180, padding: "8px 12px", borderRadius: 8, border: "1px solid #d4d0c5", background: "#fff" }} />
                      <button className="editorial-btn" type="submit" disabled={busy} style={{ padding: "8px 16px", borderRadius: 999, border: "none", background: "#18181b", color: "#fff", fontWeight: 600, cursor: "pointer" }}>
                        Submit Verdict
                      </button>
                    </form>

                    <div style={{ display: "flex", flexWrap: "wrap", gap: 10, alignItems: "center" }}>
                      <select value={actionType} onChange={(e) => setActionType(e.target.value)} style={{ padding: "8px 12px", borderRadius: 8, border: "1px solid #d4d0c5", background: "#fff" }}>
                        <option value="add_case_note">add_case_note (sandbox)</option>
                        <option value="block_ip">block_ip (policy blocked)</option>
                        <option value="freeze_account">freeze_account (policy blocked)</option>
                      </select>
                      <input value={actionNote} onChange={(e) => setActionNote(e.target.value)} style={{ flex: 1, minWidth: 180, padding: "8px 12px", borderRadius: 8, border: "1px solid #d4d0c5", background: "#fff" }} />
                      <label style={{ fontSize: 13, color: "#991b1b", display: "flex", alignItems: "center", gap: 6 }}>
                        <input type="checkbox" checked={killSwitch} onChange={(e) => setKillSwitch(e.target.checked)} />
                        Kill Switch ({killSwitch ? "ON" : "OFF"})
                      </label>
                      <button onClick={() => setConfirmApproveOpen(true)} disabled={busy} style={{ padding: "8px 16px", borderRadius: 999, border: "none", background: "#18181b", color: "#fff", fontWeight: 600, cursor: "pointer" }}>
                        Approve & Verify
                      </button>
                      <button onClick={() => handleAction("reject")} disabled={busy} style={{ padding: "8px 16px", borderRadius: 999, border: "1px solid #fecaca", background: "#fef2f2", color: "#991b1b", fontWeight: 600, cursor: "pointer" }}>
                        Reject (Audit)
                      </button>
                    </div>
                  </section>
                </>
              ) : (
                <div className="editorial-card" style={card}>No cases loaded yet. Click Correlate to group incidents.</div>
              )}
            </div>
          </div>
        )}

        {tab === "incidents" && (
          <section className="editorial-card" style={card}>
            <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 12, marginBottom: 16 }}>
              <div>
                <h2 className="editorial-serif" style={{ margin: 0, fontSize: 26, fontWeight: 400 }}>Ingested Incidents</h2>
                <p style={{ margin: "4px 0 0", color: "#71717a", fontSize: 13 }}>Raw fraud and network alerts before correlation.</p>
              </div>
              <div style={{ display: "flex", gap: 8 }}>
                <select value={domainFilter} onChange={(e) => setDomainFilter(e.target.value)} style={{ padding: "6px 10px", borderRadius: 8, border: "1px solid #d4d0c5", background: "#fff" }}>
                  <option value="">All domains</option>
                  <option value="fraud">fraud</option>
                  <option value="network">network</option>
                </select>
                <select value={riskFilter} onChange={(e) => setRiskFilter(e.target.value)} style={{ padding: "6px 10px", borderRadius: 8, border: "1px solid #d4d0c5", background: "#fff" }}>
                  <option value="">All severities</option>
                  <option value="high">high</option>
                  <option value="medium">medium</option>
                  <option value="low">low</option>
                </select>
              </div>
            </div>
            <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
              <thead>
                <tr style={{ borderBottom: "1px solid #e4e1d8", textAlign: "left", color: "#71717a" }}>
                  <th style={{ padding: 10 }}>ID</th>
                  <th style={{ padding: 10 }}>Domain</th>
                  <th style={{ padding: 10 }}>Severity</th>
                  <th style={{ padding: 10 }}>Event / Model</th>
                </tr>
              </thead>
              <tbody>
                {incidents.map((inc) => (
                  <tr key={inc.event_id} onClick={() => setSelectedIncident(inc)} tabIndex={0} onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); setSelectedIncident(inc); } }} style={{ cursor: "pointer" }}>
<td style={{ padding: 10 }}><strong>{inc.event_id}</strong></td>
<td style={{ padding: 10 }}>{inc.domain}</td>
<td style={{ padding: 10 }}><span style={pillStyle(inc.risk_level === "high" || inc.risk_level === "critical" ? "high" : "medium")}>{inc.risk_level}</span></td>
<td style={{ padding: 10, color: "#3f3f46" }}>{inc.event_type} · {inc.model_name} ({inc.score.toFixed(2)})</td>
</tr>
                ))}
              </tbody>
            </table>
          </section>
        )}

        {tab === "audit" && (
          <section className="editorial-card" style={card}>
            <h2 className="editorial-serif" style={{ margin: "0 0 4px", fontSize: 26, fontWeight: 400 }}>Audit Log</h2>
            <p style={{ margin: "0 0 16px", color: "#71717a", fontSize: 13 }}>Immutable record of analyst reviews and policy-gated action checks.</p>
            <div style={{ display: "grid", gap: 10 }}>
              {auditLogs.map((log, idx) => (
                <div key={idx} style={{ padding: 14, borderRadius: 10, background: "#f6f4ef", border: "1px solid #e4e1d8", display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 10 }}>
                  <div>
                    <strong>{log.action_type}</strong> · <span style={{ color: "#71717a" }}>{log.case_id}</span>
                    <div style={{ fontSize: 12, color: "#3f3f46", marginTop: 4 }}>{log.reason}</div>
                  </div>
                  <span style={pillStyle(log.allowed ? "ok" : "bad")}>{log.allowed ? "ALLOWED" : "BLOCKED"}</span>
                </div>
              ))}
            </div>
          </section>
        )}

        {tab === "models" && (() => {
          const metricsObj = (modelMetrics ?? {}) as Record<string, any>;
          const honesty = (metricsObj.honesty_summary ?? {}) as Record<string, any>;
          const fingraph = (metricsObj.fingraph ?? metricsObj.models?.fingraph ?? null) as Record<string, any> | null;
          const sentinel = (metricsObj.sentinel ?? metricsObj.models?.sentinel ?? null) as Record<string, any> | null;
          const correlation = (metricsObj.correlation ?? metricsObj.models?.correlation ?? null) as Record<string, any> | null;

          const fgModels = Array.isArray(fingraph?.models) ? fingraph.models : [];
          const fgLr = fgModels.find((m: any) => String(m?.model ?? m?.name ?? "").toLowerCase().includes("logistic"));
          const fgLgbm = fgModels.find((m: any) => String(m?.model ?? m?.name ?? "").toLowerCase().includes("lightgbm"));

          const sentModels = Array.isArray(sentinel?.models) ? sentinel.models : [];
          const sentHonesty = sentinel?.data_honesty_badge ? String(sentinel.data_honesty_badge) : "";
          const pickSentModel = (keys: string[]) =>
            sentModels.find((m: any) => keys.some((k) => String(m?.model ?? m?.name ?? "").toLowerCase().includes(k)));
                    const sentIso = sentModels.find((m: any) => String(m?.model ?? m?.name ?? "").toLowerCase().includes("isolation"));
          const sentAe = sentModels.find((m: any) => String(m?.model ?? m?.name ?? "").toLowerCase().includes("autoencoder"));
          const sentIsoResolved = sentIso ?? pickSentModel(["isolation", "iforest"]);
          const sentAeResolved = sentAe ?? pickSentModel(["autoencoder", "ae", "pytorch"]);

          const corrRule = correlation?.co_occurrence_rule_eval ?? null;
          const fmtNum = (v: unknown, digits = 4) =>
            typeof v === "number" && Number.isFinite(v) ? v.toFixed(digits) : "n/a";

          const badges: Array<{ label: string; active: boolean }> = [
            {
              label: `FinGraph: ${honesty.fingraph_synthetic_or_sample ?? fingraph?.is_synthetic_or_sample ? "Synthetic/Sample" : "Real"}`,
              active: Boolean(honesty.fingraph_synthetic_or_sample ?? fingraph?.is_synthetic_or_sample),
            },
            {
              label: `Sentinel: ${honesty.sentinel_badge ?? (sentinel?.is_synthetic ? "Synthetic Demo" : "Verified")}`,
              active: Boolean(honesty.sentinel_is_synthetic ?? sentinel?.is_synthetic),
            },
            {
              label: `Correlation: ${honesty.correlation_badge ?? (correlation?.is_synthetic ? "Synthetic Suite" : "Verified")}`,
              active: Boolean(honesty.correlation_is_synthetic ?? correlation?.is_synthetic),
            },
          ];

          const notes = [
            fingraph?.dataset_card_note ? `FinGraph: ${fingraph.dataset_card_note}` : null,
            ...sentModels
              .filter((m: any) => m?.investigation_note)
              .map((m: any) => `Sentinel (${m.model}): ${m.investigation_note}`),
          ].filter(Boolean) as string[];

          const rows: Array<{ name: string; metric: string; result: string; note: string }> = [
            {
              name: "FinGraph (Logistic Regression)",
              metric: "PR-AUC",
              result: fmtNum(fgLr?.pr_auc ?? fgLr?.metrics?.pr_auc),
              note: String(fingraph?.dataset_name ?? "fingraph_eval.json"),
            },
            {
              name: "FinGraph (LightGBM + SHAP)",
              metric: "PR-AUC",
              result: fmtNum(fgLgbm?.pr_auc ?? fgLgbm?.metrics?.pr_auc),
              note: `P@50: ${fmtNum(fgLgbm?.precision_at_50 ?? fgLgbm?.p_at_50 ?? fgLgbm?.metrics?.precision_at_50)}`,
            },
            {
              name: "Sentinel (Isolation Forest)",
              metric: "PR-AUC",
              result: fmtNum(sentIsoResolved?.pr_auc ?? sentIsoResolved?.metrics?.pr_auc),
              note: [sentIsoResolved?.investigation_note ?? `False alerts: ${sentIsoResolved?.false_alert_count ?? "n/a"}`, sentHonesty].filter(Boolean).join(" | "),
            },
            {
              name: "Sentinel (PyTorch Autoencoder)",
              metric: "PR-AUC",
              result: fmtNum(sentAeResolved?.pr_auc ?? sentAeResolved?.metrics?.pr_auc),
              note: [sentAeResolved?.investigation_note ?? `False alerts: ${sentAeResolved?.false_alert_count ?? "n/a"}`, sentHonesty].filter(Boolean).join(" | "),
            },
            {
              name: "Correlation (Co-Occurrence Rule)",
              metric: "Precision / Recall",
              result: corrRule ? `${fmtNum(corrRule.precision)} / ${fmtNum(corrRule.recall)}` : "n/a",
              note: corrRule ? `TP=${corrRule.tp ?? 0}, FP=${corrRule.fp ?? 0}, FN=${corrRule.fn ?? 0}` : "correlation_eval.json",
            },
          ];

          return (
            <section className="editorial-card" style={card}>
              <h2 className="editorial-serif" style={{ margin: "0 0 4px", fontSize: 26, fontWeight: 400 }}>Benchmarks & Ablation</h2>
              <p style={{ margin: "0 0 12px", color: "#71717a", fontSize: 13 }}>
                {metricsObj.loaded
                  ? `Live evaluation artifacts loaded from ${metricsObj.source_dir ?? "docs/evaluation"}.`
                  : "Evaluation artifacts not loaded yet; no hardcoded fallback figures are shown."}
              </p>
              <div style={{ display: "flex", flexWrap: "wrap", gap: 8, marginBottom: 14 }}>
                {badges.map((b) => (
                  <span
                    key={b.label}
                    style={{
                      fontSize: 12,
                      padding: "4px 10px",
                      borderRadius: 999,
                      background: b.active ? "#fef3c7" : "#ecfdf5",
                      color: b.active ? "#92400e" : "#065f46",
                      border: `1px solid ${b.active ? "#fcd34d" : "#a7f3d0"}`,
                    }}
                  >
                    {b.label}
                  </span>
                ))}
              </div>
              {notes.length > 0 && (
                <div style={{ marginBottom: 14, padding: "10px 12px", borderRadius: 8, background: "#fffbeb", border: "1px solid #fde68a", fontSize: 12, color: "#78350f" }}>
                  {notes.map((n) => (
                    <div key={n} style={{ marginBottom: 4 }}>{n}</div>
                  ))}
                </div>
              )}
              <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13, marginBottom: 18 }}>
                <thead>
                  <tr style={{ borderBottom: "1px solid #e4e1d8", textAlign: "left", color: "#71717a" }}>
                    <th style={{ padding: 10 }}>Model / Check</th>
                    <th style={{ padding: 10 }}>Metric</th>
                    <th style={{ padding: 10 }}>Result</th>
                    <th style={{ padding: 10 }}>Notes</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r, idx) => (
                    <tr key={r.name} style={{ borderBottom: idx < rows.length - 1 ? "1px solid #f1efe9" : "none" }}>
                      <td style={{ padding: 10 }}>{r.name}</td>
                      <td style={{ padding: 10 }}>{r.metric}</td>
                      <td style={{ padding: 10 }}>{r.result}</td>
                      <td style={{ padding: 10, color: "#71717a" }}>{r.note}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {modelMetrics && (
                <pre style={{ margin: 0, padding: 14, borderRadius: 10, background: "#18181b", color: "#e4e1d8", fontSize: 12, overflowX: "auto" }}>
                  {JSON.stringify(modelMetrics, null, 2)}
                </pre>
              )}
            </section>
          );
        })()}
      </main>
    
      <IncidentDetailDrawer incident={selectedIncident} onClose={() => setSelectedIncident(null)} />
</div>

      <Gate2Panel />

      <PolicyConfirmDialog
        open={confirmApproveOpen}
        caseId={selectedCaseId}
        actionType={actionType}
        killSwitch={killSwitch}
        busy={busy}
        onCancel={() => setConfirmApproveOpen(false)}
        onConfirm={() => {
          setConfirmApproveOpen(false);
          void handleAction("approve");
        }}
      />
      <PolicyToast toast={policyToast} onDismiss={() => setPolicyToast(null)} />
    </>
  );
}

export default App;



