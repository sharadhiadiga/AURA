import { CircleDot, Mic, MicOff } from "lucide-react";
import type { MediaPermissionState } from "../../media/useCameraCapture";

interface AudioCaptureCardProps {
  permission: MediaPermissionState;
  errorMessage: string | null;
  isRecording: boolean;
  level: number;
  secondsLeft?: number;
  onEnable: () => void;
  onDisable: () => void;
}

export function AudioCaptureCard({
  permission,
  errorMessage,
  isRecording,
  level,
  secondsLeft = 3,
  onEnable,
  onDisable,
}: AudioCaptureCardProps) {
  return (
    <div className="aura-card-subtle" style={{ display: "grid", gap: "0.75rem" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem" }}>
        <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", fontWeight: 600 }}>
          <Mic size={18} color="var(--accent-lavender)" aria-hidden="true" />
          <span>Microphone (3s 16 kHz WAV)</span>
        </div>
        {isRecording && (
          <span
            role="status"
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: "0.35rem",
              fontSize: "0.78rem",
              fontWeight: 700,
              color: "#fecaca",
              background: "rgba(239, 68, 68, 0.25)",
              padding: "0.18rem 0.6rem",
              borderRadius: "var(--radius-pill)",
            }}
          >
            <CircleDot size={12} aria-hidden="true" />
            REC
          </span>
        )}
      </div>

      {permission === "ready" ? (
        <>
          <div
            aria-label="Microphone audio level"
            style={{
              height: "12px",
              borderRadius: "var(--radius-pill)",
              background: "rgba(196, 181, 253, 0.14)",
              overflow: "hidden",
            }}
          >
            <div
              style={{
                width: `${Math.round(level * 100)}%`,
                height: "100%",
                background: "var(--accent-teal)",
                transition: "width 80ms linear",
              }}
            />
          </div>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "0.5rem" }}>
            <span style={{ fontSize: "0.82rem", color: "var(--text-muted)" }}>
              {isRecording ? `Recording 3s mono WAV... (${secondsLeft}s)` : "Ready to record during check-in."}
            </span>
            <button type="button" className="aura-btn aura-btn-secondary" onClick={onDisable} disabled={isRecording}>
              <MicOff size={15} aria-hidden="true" />
              Stop Mic
            </button>
          </div>
        </>
      ) : (
        <div style={{ display: "grid", gap: "0.6rem" }}>
          {errorMessage && (
            <p role="alert" style={{ margin: 0, fontSize: "0.86rem", color: "var(--warning)" }}>
              {errorMessage}
            </p>
          )}
          <button
            type="button"
            className="aura-btn aura-btn-secondary"
            onClick={onEnable}
            disabled={permission === "requesting"}
          >
            <Mic size={16} aria-hidden="true" />
            {permission === "requesting" ? "Requesting Microphone..." : "Enable Microphone"}
          </button>
        </div>
      )}
    </div>
  );
}
