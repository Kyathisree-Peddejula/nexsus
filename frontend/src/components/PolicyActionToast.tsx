import React from "react";

export interface PolicyToastState {
  kind: "allowed" | "blocked" | "error";
  title: string;
  detail: string;
  verification?: string;
}

interface PolicyConfirmDialogProps {
  open: boolean;
  caseId: string;
  actionType: string;
  killSwitch: boolean;
  busy: boolean;
  onCancel: () => void;
  onConfirm: () => void;
}

function getRiskLevel(actionType: string, killSwitch: boolean): "HIGH" | "MEDIUM" | "LOW" {
  if (killSwitch || actionType === "block_ip" || actionType === "freeze_account") return "HIGH";
  if (actionType === "approve") return "MEDIUM";
  return "LOW";
}

export const PolicyConfirmDialog: React.FC<PolicyConfirmDialogProps> = ({
  open,
  caseId,
  actionType,
  killSwitch,
  busy,
  onCancel,
  onConfirm,
}) => {
  if (!open) return null;
  const risk = getRiskLevel(actionType, killSwitch);

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="policy-confirm-title"
      style={{
        position: "fixed",
        inset: 0,
        background: "rgba(24, 24, 27, 0.45)",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: 16,
        zIndex: 60,
      }}
    >
      <div
        style={{
          width: "100%",
          maxWidth: 440,
          background: "#ffffff",
          border: "1px solid #e4e1d8",
          borderRadius: 14,
          padding: 20,
          boxShadow: "0 18px 40px rgba(24, 24, 27, 0.18)",
        }}
      >
        <div style={{ fontSize: 11, letterSpacing: "0.12em", textTransform: "uppercase", color: "#71717a" }}>
          Policy Approval Check
        </div>
        <h3 id="policy-confirm-title" className="editorial-serif" style={{ margin: "4px 0 12px", fontSize: 22, fontWeight: 400 }}>
          Confirm Approve &amp; Verify
        </h3>
        <dl style={{ margin: 0, display: "grid", gap: 8, fontSize: 13 }}>
          <div style={{ display: "flex", justifyContent: "space-between", gap: 12 }}>
            <dt style={{ color: "#71717a" }}>Case ID</dt>
            <dd style={{ margin: 0, fontWeight: 600, color: "#18181b" }}>{caseId || "none"}</dd>
          </div>
          <div style={{ display: "flex", justifyContent: "space-between", gap: 12 }}>
            <dt style={{ color: "#71717a" }}>Action</dt>
            <dd style={{ margin: 0, fontWeight: 600, color: "#18181b" }}>{actionType}</dd>
          </div>
          <div style={{ display: "flex", justifyContent: "space-between", gap: 12 }}>
            <dt style={{ color: "#71717a" }}>Risk Level</dt>
            <dd style={{ margin: 0, fontWeight: 700, color: risk === "HIGH" ? "#991b1b" : "#18181b" }}>{risk}</dd>
          </div>
          <div style={{ display: "flex", justifyContent: "space-between", gap: 12 }}>
            <dt style={{ color: "#71717a" }}>Kill Switch</dt>
            <dd style={{ margin: 0, fontWeight: 600, color: killSwitch ? "#991b1b" : "#166534" }}>
              {killSwitch ? "ON" : "OFF"}
            </dd>
          </div>
        </dl>
        <div style={{ marginTop: 18, display: "flex", justifyContent: "flex-end", gap: 8 }}>
          <button
            type="button"
            onClick={onCancel}
            disabled={busy}
            style={{ padding: "8px 14px", borderRadius: 999, border: "1px solid #d4d0c5", background: "#fff", color: "#18181b", cursor: "pointer" }}
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={onConfirm}
            disabled={busy}
            style={{ padding: "8px 16px", borderRadius: 999, border: "none", background: "#18181b", color: "#fff", fontWeight: 600, cursor: "pointer" }}
          >
            Confirm &amp; Verify
          </button>
        </div>
      </div>
    </div>
  );
};

interface PolicyToastProps {
  toast: PolicyToastState | null;
  onDismiss: () => void;
}

export const PolicyToast: React.FC<PolicyToastProps> = ({ toast, onDismiss }) => {
  if (!toast) return null;
  const isAllowed = toast.kind === "allowed";
  const border = isAllowed ? "#86efac" : "#fca5a5";
  const bg = isAllowed ? "#f0fdf4" : "#fef2f2";
  const fg = isAllowed ? "#166534" : "#991b1b";

  return (
    <div
      role="status"
      aria-live="polite"
      className={isAllowed ? "policy-toast-ok" : "policy-toast-shake"}
      style={{
        position: "fixed",
        right: 20,
        bottom: 20,
        maxWidth: 380,
        background: bg,
        color: fg,
        border: `1px solid ${border}`,
        borderRadius: 12,
        padding: "12px 14px",
        boxShadow: "0 12px 28px rgba(24, 24, 27, 0.14)",
        zIndex: 70,
        display: "flex",
        alignItems: "flex-start",
        justifyContent: "space-between",
        gap: 12,
      }}
    >
      <div style={{ fontSize: 13 }}>
        <div style={{ fontWeight: 700 }}>
          {isAllowed ? "? " : "? "}
          {toast.title}
        </div>
        <div style={{ marginTop: 2 }}>{toast.detail}</div>
        {toast.verification && (
          <div style={{ marginTop: 4, fontSize: 11, textTransform: "uppercase", letterSpacing: "0.06em" }}>
            Verification: {toast.verification}
          </div>
        )}
      </div>
      <button
        type="button"
        aria-label="Dismiss notification"
        onClick={onDismiss}
        style={{ background: "transparent", border: "none", color: fg, fontWeight: 700, cursor: "pointer", padding: 0 }}
      >
        ?
      </button>
    </div>
  );
};
