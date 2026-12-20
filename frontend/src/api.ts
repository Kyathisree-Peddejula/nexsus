export interface EntityRef {
  entity_type: string;
  canonical_value: string;
  is_synthetic?: boolean;
}

export interface InvestigatorReport {
  case_id: string;
  engine: string;
  executive_summary: string;
  observed_evidence: Array<{
    claim: string;
    evidence_refs: string[];
    evidence_type: string;
  }>;
  hypotheses: Array<{
    text: string;
    supporting: string[];
    contradicting: string[];
  }>;
  missing_information: string[];
  recommended_next_steps: string[];
  action_requires_human_approval: boolean;
}

export interface CaseRecord {
  case_id: string;
  incident_ids: string[];
  shared_entities: EntityRef[];
  correlation_rule: string;
  window_minutes: number;
  severity: string;
  status: string;
  latest_report?: InvestigatorReport | null;
}

export interface AuditLogEntry {
  timestamp: string;
  case_id: string;
  action_type: string;
  risk_level: string;
  approved_by: string | null;
  allowed: boolean;
  reason: string;
  result: string;
  verified_result: boolean;
}

export interface IncidentRecord {
  event_id: string;
  domain: "fraud" | "network";
  event_type: string;
  event_time: string;
  score: number;
  risk_level: "low" | "medium" | "high" | "critical";
  model_name: string;
  model_version: string;
  dataset_id: string;
  review_status?: string;
  evidence_refs?: string[];
  entity_refs?: EntityRef[];
}

const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API ${res.status}: ${text || res.statusText}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => requestJson<{ status: string }>("/health"),
  listIncidents: (domain?: string, riskLevel?: string) => {
    const params = new URLSearchParams();
    if (domain) params.set("domain", domain);
    if (riskLevel) params.set("risk_level", riskLevel);
    const qs = params.toString() ? `?${params.toString()}` : "";
    return requestJson<IncidentRecord[]>(`/incidents${qs}`);
  },
  listCases: () => requestJson<CaseRecord[]>("/cases"),
  correlateCases: (windowMinutes: number) =>
    requestJson<{ cases_count: number; cases: CaseRecord[] }>("/cases/correlate", {
      method: "POST",
      body: JSON.stringify({ window_minutes: windowMinutes }),
    }),
  investigateCase: (caseId: string) =>
    requestJson<InvestigatorReport>(`/cases/${encodeURIComponent(caseId)}/investigate`, {
      method: "POST",
    }),
  submitReview: (caseId: string, analystId: string, verdict: string, notes: string) =>
    requestJson<{ case: CaseRecord }>(`/cases/${encodeURIComponent(caseId)}/review`, {
      method: "POST",
      body: JSON.stringify({ analyst_id: analystId, verdict, notes }),
    }),
  runSandboxAction: (
    caseId: string,
    actionType: string,
    analystId: string,
    analystApproved: boolean,
    noteText: string,
    killSwitchActive = false
  ) =>
    requestJson<AuditLogEntry>(`/cases/${encodeURIComponent(caseId)}/actions`, {
      method: "POST",
      body: JSON.stringify({
        action_type: actionType,
        analyst_id: analystId,
        analyst_approved: analystApproved,
        kill_switch_active: killSwitchActive,
        payload: { note: noteText },
      }),
    }),
  listAuditLogs: () => requestJson<AuditLogEntry[]>("/audit-logs"),
};
