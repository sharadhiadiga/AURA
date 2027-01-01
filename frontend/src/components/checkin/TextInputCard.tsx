import { FileText } from "lucide-react";
import { BACKEND_LIMITS } from "../../config/constants";

interface TextInputCardProps {
  value: string;
  onChange: (val: string) => void;
  storeTextConsented: boolean;
}

export function TextInputCard({ value, onChange, storeTextConsented }: TextInputCardProps) {
  return (
    <div className="aura-card-subtle" style={{ display: "grid", gap: "0.55rem" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem" }}>
        <label htmlFor="aura-checkin-text" style={{ display: "flex", alignItems: "center", gap: "0.5rem", fontWeight: 600 }}>
          <FileText size={18} color="var(--accent-lavender)" aria-hidden="true" />
          <span>How are you feeling right now? (Optional text)</span>
        </label>
        <span className="tabular-nums" style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>
          {value.length} / {BACKEND_LIMITS.maxTextChars}
        </span>
      </div>

      <textarea
        id="aura-checkin-text"
        rows={3}
        maxLength={BACKEND_LIMITS.maxTextChars}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder="Write a brief note (e.g., overwhelmed with deadlines, feeling calm, tired)..."
        style={{
          width: "100%",
          padding: "0.7rem 0.85rem",
          borderRadius: "var(--radius-sm)",
          border: "1px solid var(--border-strong)",
          background: "rgba(13, 10, 26, 0.72)",
          resize: "vertical",
        }}
      />

      <span style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>
        {storeTextConsented
          ? "Text storage opt-in is enabled (crisis-flagged text is never stored)."
          : "Text is analyzed in memory and not stored (store_text is off)."}
      </span>
    </div>
  );
}
