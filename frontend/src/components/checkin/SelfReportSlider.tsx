import { SlidersHorizontal } from "lucide-react";

interface SelfReportSliderProps {
  enabled: boolean;
  valence: number;
  arousal: number;
  onToggle: (enabled: boolean) => void;
  onChange: (valence: number, arousal: number) => void;
}

export function SelfReportSlider({
  enabled,
  valence,
  arousal,
  onToggle,
  onChange,
}: SelfReportSliderProps) {
  return (
    <div className="aura-card-subtle" style={{ display: "grid", gap: "0.75rem" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem" }}>
        <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", fontWeight: 600 }}>
          <SlidersHorizontal size={18} color="var(--accent-teal)" aria-hidden="true" />
          <span>Optional Self-Report Calibration</span>
        </div>
        <label style={{ display: "inline-flex", alignItems: "center", gap: "0.45rem", fontSize: "0.88rem", cursor: "pointer" }}>
          <input
            type="checkbox"
            checked={enabled}
            onChange={(e) => onToggle(e.target.checked)}
            style={{ accentColor: "var(--accent-teal)" }}
          />
          <span>Include self-report</span>
        </label>
      </div>

      {enabled ? (
        <div className="aura-grid-2">
          <label style={{ display: "grid", gap: "0.35rem" }}>
            <span style={{ display: "flex", justifyContent: "space-between", fontSize: "0.86rem" }}>
              <span>Valence (Unpleasant → Pleasant)</span>
              <span className="tabular-nums">{valence.toFixed(2)}</span>
            </span>
            <input
              type="range"
              min={-1}
              max={1}
              step={0.05}
              value={valence}
              onChange={(e) => onChange(parseFloat(e.target.value), arousal)}
              style={{ accentColor: "var(--accent-teal)" }}
            />
          </label>

          <label style={{ display: "grid", gap: "0.35rem" }}>
            <span style={{ display: "flex", justifyContent: "space-between", fontSize: "0.86rem" }}>
              <span>Arousal (Low Energy → Energized)</span>
              <span className="tabular-nums">{arousal.toFixed(2)}</span>
            </span>
            <input
              type="range"
              min={-1}
              max={1}
              step={0.05}
              value={arousal}
              onChange={(e) => onChange(valence, parseFloat(e.target.value))}
              style={{ accentColor: "var(--accent-teal)" }}
            />
          </label>
        </div>
      ) : (
        <span style={{ fontSize: "0.82rem", color: "var(--text-muted)" }}>
          Stored separately as ground truth for per-user calibration; never used in modality fusion.
        </span>
      )}
    </div>
  );
}
