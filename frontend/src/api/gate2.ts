export type Role = "analyst" | "reviewer" | "admin";

export interface AuthContext {
  actorId: string;
  role: Role;
}

export interface ApprovalRecord {
  request_id: string;
  case_id: string;
  action: string;
  proposed_by: string;
  status: string;
  approved_by?: string | null;
}

export interface AuditVerifyResult {
  valid: boolean;
  broken_at_index: number | null;
  count: number;
}

export interface KillSwitchEvent {
  actor_id: string;
  role: string;
  enabled: boolean;
  reason: string;
  created_at: string;
}

export interface ModelMetricsResponse {
  status?: string;
  fingraph?: {
    status?: string;
    models?: Array<Record<string, unknown>>;
    sample_shap_factors?: string[];
  };
  sentinel?: {
    status?: string;
    models?: Array<Record<string, unknown>>;
  };
}

const API_BASE =
  (import.meta as { env?: Record<string, string> }).env?.VITE_API_BASE_URL ||
  "http://127.0.0.1:8000";

function headers(auth: AuthContext): HeadersInit {
  return {
    "Content-Type": "application/json",
    "X-Analyst-Id": auth.actorId,
    "X-Analyst-Role": auth.role,
  };
}

async function req<T>(path: string, auth: AuthContext, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: { ...headers(auth), ...(init?.headers || {}) },
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(typeof data?.detail === "string" ? data.detail : JSON.stringify(data));
  }
  return data as T;
}

export const gate2Api = {
  verifyAudit: (auth: AuthContext) => req<AuditVerifyResult>("/gate2/audit/verify", auth),
  killSwitchHistory: (auth: AuthContext) =>
    req<KillSwitchEvent[]>("/gate2/kill-switch/history", auth),
  toggleKillSwitch: (auth: AuthContext, enabled: boolean, reason: string) =>
    req<KillSwitchEvent>("/gate2/kill-switch", auth, {
      method: "POST",
      body: JSON.stringify({ enabled, reason }),
    }),
  createApproval: (
    auth: AuthContext,
    payload: { request_id: string; case_id: string; action: string; proposed_by: string }
  ) =>
    req<ApprovalRecord>("/gate2/approvals", auth, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  approveRequest: (auth: AuthContext, requestId: string, approvedBy: string) =>
    req<ApprovalRecord>(`/gate2/approvals/${encodeURIComponent(requestId)}/approve`, auth, {
      method: "POST",
      body: JSON.stringify({ approved_by: approvedBy }),
    }),
  evaluateAction: (
    auth: AuthContext,
    payload: {
      case_id: string;
      action: string;
      approval_request_id?: string;
      kill_switch_active?: boolean;
    }
  ) =>
    req<{ allowed: boolean; reason: string; audit: Record<string, unknown> }>(
      "/gate2/actions/evaluate",
      auth,
      { method: "POST", body: JSON.stringify(payload) }
    ),
  validateEvidence: (auth: AuthContext, evidenceRefs: string[], knownIncidentIds: string[]) =>
    req<{ verified: string[]; unverified: string[] }>("/gate2/evidence/validate", auth, {
      method: "POST",
      body: JSON.stringify({
        evidence_refs: evidenceRefs,
        known_incident_ids: knownIncidentIds,
      }),
    }),
  correlate: (
    auth: AuthContext,
    incidents: Array<Record<string, unknown>>,
    syntheticLinks?: Array<Record<string, unknown>>
  ) =>
    req<{
      nodes: Array<Record<string, unknown>>;
      edges: Array<Record<string, unknown>>;
      clusters: Array<Record<string, unknown>>;
    }>("/gate2/correlate", auth, {
      method: "POST",
      body: JSON.stringify({ incidents, synthetic_links: syntheticLinks ?? null }),
    }),
  modelMetrics: (auth: AuthContext) => req<ModelMetricsResponse>("/gate2/models/metrics", auth),
};
