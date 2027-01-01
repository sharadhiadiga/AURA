import { useEffect, useState } from "react";

const PHASES = [
  { label: "Inhale", seconds: 4 },
  { label: "Hold", seconds: 4 },
  { label: "Exhale", seconds: 4 },
  { label: "Hold", seconds: 4 },
] as const;

export function BoxBreathingTimer() {
  const [running, setRunning] = useState(false);
  const [phaseIdx, setPhaseIdx] = useState(0);
  const [secLeft, setSecLeft] = useState(4);

  useEffect(() => {
    if (!running) return;
    const timer = window.setInterval(() => {
      setSecLeft((prev) => {
        if (prev > 1) return prev - 1;
        setPhaseIdx((p) => (p + 1) % PHASES.length);
        return 4;
      });
    }, 1000);
    return () => window.clearInterval(timer);
  }, [running]);

  const currentPhase = PHASES[phaseIdx];

  return (
    <div className="aura-card-subtle" style={{ display: "grid", gap: "0.75rem", justifyItems: "center", textAlign: "center" }}>
      <div style={{ fontWeight: 700, fontSize: "1rem" }}>4-4-4-4 Box Breathing (Optional)</div>
      <div
        aria-live="polite"
        style={{
          width: "110px",
          height: "110px",
          borderRadius: "50%",
          border: "3px solid var(--accent-teal)",
          background: running ? "rgba(45, 212, 191, 0.16)" : "rgba(196, 181, 253, 0.08)",
          display: "grid",
          placeItems: "center",
          transition: "transform 800ms ease",
          transform: running && currentPhase.label === "Inhale" ? "scale(1.08)" : "scale(1)",
        }}
      >
        <div>
          <div style={{ fontWeight: 700, color: "var(--accent-teal)" }}>
            {running ? currentPhase.label : "Ready"}
          </div>
          <div className="tabular-nums" style={{ fontSize: "1.25rem", fontWeight: 700 }}>
            {running ? `${secLeft}s` : "4-4-4-4"}
          </div>
        </div>
      </div>
      <button
        type="button"
        className="aura-btn aura-btn-secondary"
        onClick={() => {
          if (running) {
            setRunning(false);
            setPhaseIdx(0);
            setSecLeft(4);
          } else {
            setRunning(true);
          }
        }}
      >
        {running ? "Stop Breathing Guide" : "Start Box Breathing"}
      </button>
    </div>
  );
}
