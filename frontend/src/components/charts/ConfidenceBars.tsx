import type { ModalityOutput } from "../../types/api";

interface ConfidenceBarsProps {
  modalities: Record<string, ModalityOutput | null | undefined>;
  weights: Record<string, number>;
  skipped: string[];
}

const MODALITY_LABELS: Record<string, string> = {
  face: "Face (Expression)",
  speech: "Voice (Tone)",
  text: "Text (Language)",
};

export function ConfidenceBars({ modalities, weights, skipped }: ConfidenceBarsProps) {
  const names = ["face", "speech", "text"];

  return (
    <div style={{ display: "grid", gap: "0.75rem" }}>
      {names.map((name) => {
        const mod = modalities[name];
        const weight = weights[name];
        const isSkipped = !mod || skipped.includes(name);

        return (
          <div key={name} className="aura-card-subtle" style={{ padding: "0.75rem 0.9rem" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem", marginBottom: "0.35rem" }}>
              <span style={{ fontWeight: 600, fontSize: "0.92rem" }}>
                {MODALITY_LABELS[name] || name}
              </span>
              <span className="tabular-nums" style={{ fontSize: "0.82rem", color: "var(--text-secondary)" }}>
                {isSkipped ? (
                  "Skipped / Unavailable"
                ) : (
                  <>
                    Conf: {Math.round(mod.confidence * 100)}% · Weight:{" "}
                    {typeof weight === "number" ? `${Math.round(weight * 100)}%` : "0%"}
                    {mod.stub ? " (SIMULATED)" : ""}
                  </>
                )}
              </span>
            </div>

            <div
              role="progressbar"
              aria-label={`${MODALITY_LABELS[name] || name} confidence`}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={isSkipped ? 0 : Math.round(mod.confidence * 100)}
              style={{
                height: "8px",
                borderRadius: "var(--radius-pill)",
                background: "rgba(196, 181, 253, 0.14)",
                overflow: "hidden",
              }}
            >
              <div
                style={{
                  width: isSkipped ? "0%" : `${Math.round(mod.confidence * 100)}%`,
                  height: "100%",
                  background: mod?.stub ? "var(--warning)" : "var(--accent-teal)",
                  borderRadius: "var(--radius-pill)",
                }}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
}
