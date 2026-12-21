import React, { useMemo, useState } from "react";

export interface AuditEntryLike {
  case_id?: string;
  action?: string;
  allowed?: boolean;
  reason?: string;
  timestamp?: string;
  created_at?: string;
}

export const AuditFilterBar: React.FC<{
  logs: AuditEntryLike[];
  onFilteredChange: (rows: AuditEntryLike[]) => void;
}> = ({ logs, onFilteredChange }) => {
  const [statusFilter, setStatusFilter] = useState<"all" | "allowed" | "blocked">("all");
  const [query, setQuery] = useState("");

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return logs.filter((row) => {
      if (statusFilter === "allowed" && row.allowed === false) return false;
      if (statusFilter === "blocked" && row.allowed !== false) return false;
      if (!q) return true;
      const hay = `${row.case_id ?? ""} ${row.action ?? ""} ${row.reason ?? ""}`.toLowerCase();
      return hay.includes(q);
    });
  }, [logs, statusFilter, query]);

  React.useEffect(() => {
    onFilteredChange(filtered);
  }, [filtered, onFilteredChange]);

  return (
    <div style={{ display: "flex", flexWrap: "wrap", gap: 8, marginBottom: 12 }}>
      <select
        aria-label="Filter audit status"
        value={statusFilter}
        onChange={(e) => setStatusFilter(e.target.value as "all" | "allowed" | "blocked")}
        style={{ padding: "6px 10px", borderRadius: 8, border: "1px solid #d4d0c5", background: "#fff" }}
      >
        <option value="all">All decisions ({logs.length})</option>
        <option value="allowed">Allowed only</option>
        <option value="blocked">Blocked only</option>
      </select>
      <input
        type="search"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        placeholder="Filter case ID, action, or reason..."
        style={{ flex: 1, minWidth: 180, padding: "6px 12px", borderRadius: 8, border: "1px solid #d4d0c5", background: "#fff" }}
      />
    </div>
  );
};

export const AuditTimestamp: React.FC<{ value?: string }> = ({ value }) => {
  if (!value) return <span style={{ color: "#71717a", fontSize: 12 }}>timestamp pending</span>;
  const parsed = new Date(value);
  const exact = Number.isNaN(parsed.getTime()) ? value : parsed.toISOString();
  return (
    <time dateTime={exact} title={exact} style={{ fontSize: 12, color: "#52525b" }}>
      {Number.isNaN(parsed.getTime()) ? value : parsed.toLocaleString()}
    </time>
  );
};

export interface BenchmarkMetricLike {
  model: string;
  split?: string;
  prevalence?: string;
  precision?: number;
  recall?: number;
  f1?: number;
  pr_auc?: number;
  note?: string;
}

export const BenchmarkHonestyPanel: React.FC<{ rows: BenchmarkMetricLike[] }> = ({ rows }) => (
  <section aria-label="Benchmark honesty and leakage notes" style={{ marginTop: 16 }}>
    <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))", gap: 10 }}>
      {rows.map((r) => {
        const perfect = [r.precision, r.recall, r.f1, r.pr_auc].some((v) => v === 1 || v === 1.0);
        return (
          <article
            key={r.model}
            style={{
              padding: 12,
              borderRadius: 10,
              background: "#f6f4ef",
              border: `1px solid ${perfect ? "#f59e0b" : "#e4e1d8"}`,
            }}
          >
            <div style={{ fontWeight: 700, color: "#18181b" }}>{r.model}</div>
            <div style={{ fontSize: 12, color: "#52525b", marginTop: 4 }}>
              Split: {r.split ?? "unreported"} ? Prevalence: {r.prevalence ?? "unreported"}
            </div>
            {perfect && (
              <div style={{ marginTop: 6, fontSize: 12, color: "#92400e", fontWeight: 600 }}>
                Leakage / overfit warning: a reported metric equals 1.0; verify split isolation before claiming generalization.
              </div>
            )}
            {r.note && <div style={{ marginTop: 6, fontSize: 12, color: "#3f3f46" }}>{r.note}</div>}
          </article>
        );
      })}
    </div>
  </section>
);

export const SkeletonCard: React.FC<{ height?: number }> = ({ height = 84 }) => (
  <div
    className="nexsus-skeleton"
    aria-hidden="true"
    style={{ height, borderRadius: 12, background: "#ebe7de" }}
  />
);
