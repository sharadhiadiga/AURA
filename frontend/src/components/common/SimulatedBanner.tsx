import { FlaskConical } from "lucide-react";

export function SimulatedBanner({
  title = "SIMULATED DATA",
  message,
}: {
  title?: string;
  message: string;
}) {
  return (
    <div
      role="status"
      style={{
        display: "flex",
        alignItems: "flex-start",
        gap: "0.65rem",
        padding: "0.75rem 1rem",
        borderRadius: "var(--radius-md)",
        background: "var(--warning-bg)",
        border: "1px dashed rgba(252, 211, 77, 0.5)",
        color: "var(--warning)",
        fontSize: "0.9rem",
      }}
    >
      <FlaskConical size={18} style={{ flexShrink: 0, marginTop: "0.15rem" }} aria-hidden="true" />
      <div>
        <strong style={{ letterSpacing: "0.03em" }}>{title}: </strong>
        <span style={{ color: "var(--text-primary)" }}>{message}</span>
      </div>
    </div>
  );
}
