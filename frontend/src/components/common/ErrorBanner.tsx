import { AlertTriangle, RefreshCw } from "lucide-react";
import { AuraApiError } from "../../api/client";

function formatErrorMessage(err: unknown): { code?: string; message: string } {
  if (err instanceof AuraApiError) {
    return { code: err.code, message: err.message };
  }
  if (err instanceof Error) {
    return { message: err.message };
  }
  return { message: "An unexpected error occurred." };
}

export function ErrorBanner({
  error,
  onRetry,
}: {
  error: unknown;
  onRetry?: () => void;
}) {
  if (!error) return null;
  const { code, message } = formatErrorMessage(error);

  return (
    <div
      role="alert"
      style={{
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        flexWrap: "wrap",
        gap: "0.75rem",
        padding: "0.85rem 1rem",
        borderRadius: "var(--radius-md)",
        background: "var(--danger-bg)",
        border: "1px solid rgba(239, 68, 68, 0.45)",
        color: "var(--danger)",
      }}
    >
      <div style={{ display: "flex", alignItems: "center", gap: "0.6rem" }}>
        <AlertTriangle size={18} aria-hidden="true" />
        <div>
          <div style={{ fontWeight: 600, color: "var(--text-primary)" }}>{message}</div>
          {code && (
            <div className="tabular-nums" style={{ fontSize: "0.78rem", color: "var(--text-muted)" }}>
              Code: {code}
            </div>
          )}
        </div>
      </div>
      {onRetry && (
        <button type="button" className="aura-btn aura-btn-secondary" onClick={onRetry}>
          <RefreshCw size={15} aria-hidden="true" />
          Retry
        </button>
      )}
    </div>
  );
}
