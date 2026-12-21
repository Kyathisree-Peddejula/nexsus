import React, { useEffect, useMemo, useRef, useState } from "react";
import cytoscape, { type ElementDefinition } from "cytoscape";

export interface EntityRefLike {
  entity_type?: string;
  canonical_value?: string;
  value?: string;
  id?: string;
  is_synthetic?: boolean;
}

export interface IncidentLike {
  event_id?: string;
  incident_id?: string;
  id?: string;
  domain?: string;
  event_type?: string;
  severity?: string;
  risk_level?: string;
  score?: number;
  model_name?: string;
  model_version?: string;
  event_time?: string;
  timestamp?: string;
  created_at?: string;
  evidence_refs?: string[];
  entity_refs?: EntityRefLike[];
  entities?: EntityRefLike[];
  entity_ids?: string[];
}

export interface CaseLike {
  case_id: string;
  correlation_rule?: string;
  window_minutes?: number;
  severity?: string;
  status?: string;
  incident_ids?: string[];
  shared_entities?: EntityRefLike[];
  synthetic_links?: Array<{
    source?: string;
    target?: string;
    rule?: string;
    evidence_refs?: string[];
    timestamp?: string;
    model_version?: string;
  }>;
  created_at?: string;
}

interface CaseGraphPanelProps {
  selectedCase: CaseLike;
  incidents: IncidentLike[];
  windowMinutes: number;
}

interface SelectedItem {
  kind: "node" | "edge";
  id: string;
  label: string;
  subtitle: string;
  rule?: string;
  evidenceRefs: string[];
  timestamp?: string;
  modelVersion?: string;
  synthetic?: boolean;
}

function getIncidentId(inc: IncidentLike): string {
  return inc.event_id ?? inc.incident_id ?? inc.id ?? "incident";
}

function getIncidentTime(inc: IncidentLike): string | undefined {
  return inc.event_time ?? inc.timestamp ?? inc.created_at;
}

function parseTimeMs(val?: string): number | null {
  if (!val) return null;
  const t = Date.parse(val);
  return Number.isFinite(t) ? t : null;
}

export const CaseGraphPanel: React.FC<CaseGraphPanelProps> = ({
  selectedCase,
  incidents,
  windowMinutes,
}) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const cyRef = useRef<cytoscape.Core | null>(null);
  const [selected, setSelected] = useState<SelectedItem | null>(null);

  const effectiveWindow = selectedCase.window_minutes ?? windowMinutes;

  const caseIncidents = useMemo(() => {
    const ids = new Set(selectedCase.incident_ids ?? []);
    const matched = incidents.filter((inc) => ids.has(getIncidentId(inc)));
    if (matched.length > 0) return matched;
    const fallback: IncidentLike[] = (selectedCase.incident_ids ?? []).map((id, idx) => ({
      event_id: id,
      domain: idx % 2 === 0 ? "fraud" : "network",
      severity: selectedCase.severity ?? "medium",
      evidence_refs: [id],
    }));
    return fallback;
  }, [incidents, selectedCase]);

  const { elements, itemLookup, hasSyntheticLink, timelineItems, windowBounds } = useMemo(() => {
    const els: ElementDefinition[] = [];
    const lookup = new Map<string, SelectedItem>();
    const rule = selectedCase.correlation_rule ?? "shared_entity_within_time_window";
    let syntheticFound = false;

    const entityMap = new Map<
      string,
      { id: string; label: string; type: string; timestamp?: string; synthetic: boolean }
    >();
    const timed: Array<{ id: string; label: string; domain: string; ms: number; rawTs: string }> = [];

    for (const inc of caseIncidents) {
      const incId = getIncidentId(inc);
      const domain = (inc.domain ?? "unknown").toLowerCase();
      const ts = getIncidentTime(inc);
      const ms = parseTimeMs(ts);
      if (ms !== null && ts) {
        timed.push({ id: incId, label: incId, domain, ms, rawTs: ts });
      }

      const sev = inc.severity ?? inc.risk_level ?? "n/a";
      lookup.set(incId, {
        kind: "node",
        id: incId,
        label: `${incId} (${domain})`,
        subtitle: `Incident ? ${sev}${inc.score !== undefined ? ` ? score ${inc.score}` : ""}`,
        rule,
        evidenceRefs: inc.evidence_refs ?? [incId],
        timestamp: ts,
        modelVersion: inc.model_version ?? inc.model_name,
      });
      els.push({
        data: {
          id: incId,
          label: incId,
          kind: "incident",
          domain: domain.includes("fraud") || domain.includes("fingraph") ? "fraud" : "network",
        },
      });

      const refs: EntityRefLike[] = [
        ...(inc.entity_refs ?? []),
        ...(inc.entities ?? []),
        ...(inc.entity_ids ?? []).map((eid) => ({ canonical_value: eid })),
      ];

      for (const ref of refs) {
        const val = ref.canonical_value ?? ref.value ?? ref.id;
        if (!val) continue;
        const entType = (ref.entity_type ?? "entity").toLowerCase();
        const entNodeId = `ent:${entType}:${val}`;
        const isSyn = Boolean(ref.is_synthetic);
        if (isSyn) syntheticFound = true;

        if (!entityMap.has(entNodeId)) {
          entityMap.set(entNodeId, {
            id: entNodeId,
            label: `${entType}: ${val}`,
            type: entType,
            timestamp: ts,
            synthetic: isSyn,
          });
        }

        const edgeId = `e:${incId}->${entNodeId}`;
        lookup.set(edgeId, {
          kind: "edge",
          id: edgeId,
          label: `${incId} ? ${val}`,
          subtitle: isSyn ? "SYNTHETIC LINK" : `Correlation Edge ? ${rule}`,
          rule,
          evidenceRefs: inc.evidence_refs ?? [incId],
          timestamp: ts,
          modelVersion: inc.model_version ?? inc.model_name,
          synthetic: isSyn,
        });
        els.push({
          data: {
            id: edgeId,
            source: incId,
            target: entNodeId,
            label: rule,
            synthetic: isSyn ? "true" : "false",
          },
        });
      }
    }

    for (const shared of selectedCase.shared_entities ?? []) {
      const val = shared.canonical_value ?? shared.value ?? shared.id;
      if (!val) continue;
      const entType = (shared.entity_type ?? "entity").toLowerCase();
      const entNodeId = `ent:${entType}:${val}`;
      const isSyn = Boolean(shared.is_synthetic);
      if (isSyn) syntheticFound = true;

      if (!entityMap.has(entNodeId)) {
        entityMap.set(entNodeId, {
          id: entNodeId,
          label: `${entType}: ${val}`,
          type: entType,
          synthetic: isSyn,
        });
      }
    }

    for (const ent of entityMap.values()) {
      lookup.set(ent.id, {
        kind: "node",
        id: ent.id,
        label: ent.label,
        subtitle: `Entity ? ${ent.type}`,
        rule,
        evidenceRefs: caseIncidents.map((i) => getIncidentId(i)).filter(Boolean),
        timestamp: ent.timestamp,
        synthetic: ent.synthetic,
      });
      els.push({
        data: {
          id: ent.id,
          label: ent.label,
          kind: "entity",
          entityType: ent.type,
        },
      });
    }

    (selectedCase.synthetic_links ?? []).forEach((link, idx) => {
      if (!link.source || !link.target) return;
      syntheticFound = true;
      const edgeId = `syn:${idx}:${link.source}->${link.target}`;
      const edgeRule = link.rule ?? "synthetic_cross_domain";
      lookup.set(edgeId, {
        kind: "edge",
        id: edgeId,
        label: `${link.source} ? ${link.target}`,
        subtitle: "SYNTHETIC LINK",
        rule: edgeRule,
        evidenceRefs: link.evidence_refs ?? [link.source, link.target],
        timestamp: link.timestamp,
        modelVersion: link.model_version,
        synthetic: true,
      });
      els.push({
        data: {
          id: edgeId,
          source: link.source,
          target: link.target,
          label: edgeRule,
          synthetic: "true",
        },
      });
    });

    timed.sort((a, b) => a.ms - b.ms);
    let bounds: { minMs: number; maxMs: number; spanMs: number; windowMs: number } | null = null;
    if (timed.length > 0) {
      const minMs = timed[0].ms;
      const maxMs = timed[timed.length - 1].ms;
      const windowMs = Math.max(1, effectiveWindow) * 60_000;
      const spanMs = Math.max(maxMs - minMs + windowMs * 0.25, windowMs, 60_000);
      bounds = { minMs, maxMs, spanMs, windowMs };
    }

    return {
      elements: els,
      itemLookup: lookup,
      hasSyntheticLink: syntheticFound,
      timelineItems: timed,
      windowBounds: bounds,
    };
  }, [caseIncidents, selectedCase, effectiveWindow]);

  useEffect(() => {
    setSelected(null);
    if (!containerRef.current) return;

    cyRef.current?.destroy();
    const cy = cytoscape({
      container: containerRef.current,
      elements,
      layout: { name: "breadthfirst", padding: 28, spacingFactor: 1.4 },
      style: [
        {
          selector: "node[kind = 'incident'][domain = 'fraud']",
          style: {
            "background-color": "#991b1b",
            label: "data(label)",
            color: "#18181b",
            "font-size": 11,
            "text-valign": "bottom",
            "text-margin-y": 6,
            width: 30,
            height: 30,
          },
        },
        {
          selector: "node[kind = 'incident'][domain = 'network']",
          style: {
            "background-color": "#1d4ed8",
            label: "data(label)",
            color: "#18181b",
            "font-size": 11,
            "text-valign": "bottom",
            "text-margin-y": 6,
            width: 30,
            height: 30,
          },
        },
        {
          selector: "node[kind = 'entity']",
          style: {
            shape: "round-rectangle",
            "background-color": "#ffffff",
            "border-color": "#52525b",
            "border-width": 1.5,
            label: "data(label)",
            color: "#27272a",
            "font-size": 10,
            "text-valign": "center",
            "text-halign": "center",
            "text-max-width": "120px",
            "text-wrap": "wrap",
            width: 128,
            height: 32,
          },
        },
        {
          selector: "edge",
          style: {
            width: 2,
            "line-color": "#71717a",
            "target-arrow-color": "#71717a",
            "target-arrow-shape": "triangle",
            "curve-style": "bezier",
            label: "data(label)",
            "font-size": 9,
            "text-rotation": "autorotate",
            "text-margin-y": -8,
            color: "#52525b",
            "text-background-color": "#f6f4ef",
            "text-background-opacity": 1,
            "text-background-padding": "2px",
          },
        },
        {
          selector: "edge[synthetic = 'true']",
          style: {
            "line-style": "dashed",
            "line-color": "#b45309",
            "target-arrow-color": "#b45309",
            color: "#92400e",
          },
        },
        {
          selector: ":selected",
          style: {
            "border-color": "#18181b",
            "border-width": 3,
          },
        },
      ],
    });

    cy.on("tap", "node, edge", (evt) => {
      const id = evt.target.id();
      const item = itemLookup.get(id);
      if (item) setSelected(item);
    });

    cyRef.current = cy;
    return () => {
      cy.destroy();
      cyRef.current = null;
    };
  }, [elements, itemLookup]);

  return (
    <div style={{ marginTop: 18, padding: 16, borderRadius: 10, background: "#f6f4ef", border: "1px solid #e4e1d8" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8, marginBottom: 12 }}>
        <div style={{ fontSize: 12, color: "#52525b" }}>
          Entity &amp; Incident Graph ? click a node or edge to inspect rule, evidence, and timestamps.
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 11 }}>
          <span style={{ display: "inline-flex", alignItems: "center", gap: 4, color: "#991b1b" }}>
            <span style={{ width: 8, height: 8, borderRadius: "50%", background: "#991b1b", display: "inline-block" }} /> Fraud
          </span>
          <span style={{ display: "inline-flex", alignItems: "center", gap: 4, color: "#1d4ed8" }}>
            <span style={{ width: 8, height: 8, borderRadius: "50%", background: "#1d4ed8", display: "inline-block" }} /> Network
          </span>
          {hasSyntheticLink && (
            <span style={{ padding: "2px 8px", borderRadius: 999, background: "#fef3c7", color: "#92400e", border: "1px dashed #b45309", fontWeight: 600 }}>
              SYNTHETIC LINK
            </span>
          )}
        </div>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: selected ? "1fr 270px" : "1fr", gap: 12, alignItems: "stretch" }}>
        <div
          ref={containerRef}
          style={{
            height: 270,
            borderRadius: 8,
            background: "#ffffff",
            border: "1px solid #e4e1d8",
          }}
        />

        {selected && (
          <aside style={{ padding: 12, borderRadius: 8, background: "#ffffff", border: "1px solid #d4d0c5", fontSize: 12 }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "start", gap: 8 }}>
              <div>
                <div style={{ fontSize: 10, letterSpacing: "0.12em", textTransform: "uppercase", color: "#71717a" }}>
                  {selected.kind} inspector
                </div>
                <strong style={{ color: "#18181b" }}>{selected.label}</strong>
              </div>
              <button
                type="button"
                aria-label="Close inspector"
                onClick={() => setSelected(null)}
                style={{ border: "1px solid #e4e1d8", background: "#f6f4ef", borderRadius: 6, cursor: "pointer", padding: "2px 6px" }}
              >
                ?
              </button>
            </div>
            <div style={{ color: "#52525b", marginTop: 4 }}>{selected.subtitle}</div>
            {selected.synthetic && (
              <div style={{ marginTop: 6, padding: "2px 7px", display: "inline-block", borderRadius: 999, background: "#fef3c7", color: "#92400e", fontSize: 10, fontWeight: 600 }}>
                SYNTHETIC LINK
              </div>
            )}
            <div style={{ marginTop: 10, display: "grid", gap: 5 }}>
              <div><strong>Rule:</strong> {selected.rule ?? "n/a"}</div>
              <div><strong>Model version:</strong> {selected.modelVersion ?? "n/a"}</div>
              <div><strong>Timestamp:</strong> {selected.timestamp ?? "n/a"}</div>
              <div>
                <strong>Evidence refs:</strong>{" "}
                {selected.evidenceRefs.length > 0 ? selected.evidenceRefs.join(", ") : "none"}
              </div>
            </div>
          </aside>
        )}
      </div>

      <div style={{ marginTop: 14, padding: 12, borderRadius: 8, background: "#ffffff", border: "1px solid #e4e1d8" }}>
        <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11, color: "#71717a", marginBottom: 8 }}>
          <span style={{ textTransform: "uppercase", letterSpacing: "0.1em" }}>Case Timeline</span>
          <span>Shaded correlation window: {effectiveWindow}m</span>
        </div>
        {windowBounds && timelineItems.length > 0 ? (
          <div style={{ position: "relative", height: 48, background: "#faf9f6", borderRadius: 6, border: "1px solid #ece9e0", overflow: "hidden" }}>
            <div
              style={{
                position: "absolute",
                top: 0,
                bottom: 0,
                left: "0%",
                width: `${Math.min(100, (windowBounds.windowMs / windowBounds.spanMs) * 100)}%`,
                background: "rgba(24, 24, 27, 0.08)",
                borderRight: "1px dashed #71717a",
              }}
            />
            {timelineItems.map((item) => {
              const pct = Math.min(86, Math.max(14, ((item.ms - windowBounds.minMs) / windowBounds.spanMs) * 100));
              const color = item.domain.includes("fraud") ? "#991b1b" : "#1d4ed8";
              return (
                <div
                  key={item.id}
                  title={`${item.id} ? ${item.rawTs}`}
                  style={{
                    position: "absolute",
                    top: "50%",
                    left: `${pct}%`,
                    transform: "translate(-50%, -50%)",
                    padding: "3px 7px",
                    borderRadius: 999,
                    background: "#ffffff",
                    border: `1.5px solid ${color}`,
                    color,
                    fontSize: 10,
                    whiteSpace: "nowrap",
                  }}
                >
                  {item.id} ({item.rawTs.slice(11, 16)})
                </div>
              );
            })}
          </div>
        ) : (
          <div style={{ fontSize: 12, color: "#71717a" }}>No event timestamps available for this case.</div>
        )}
      </div>
    </div>
  );
};
