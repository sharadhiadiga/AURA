import type { RefObject } from "react";
import { Camera, CameraOff, CircleDot } from "lucide-react";
import type { MediaPermissionState } from "../../media/useCameraCapture";

interface CameraCaptureCardProps {
  videoRef: RefObject<HTMLVideoElement>;
  permission: MediaPermissionState;
  errorMessage: string | null;
  isCapturing: boolean;
  onEnable: () => void;
  onDisable: () => void;
}

export function CameraCaptureCard({
  videoRef,
  permission,
  errorMessage,
  isCapturing,
  onEnable,
  onDisable,
}: CameraCaptureCardProps) {
  const isReady = permission === "ready";

  return (
    <div className="aura-card-subtle" style={{ display: "grid", gap: "0.75rem" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem" }}>
        <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", fontWeight: 600 }}>
          <Camera size={18} color="var(--accent-lavender)" aria-hidden="true" />
          <span>Camera (224×224 JPEG)</span>
        </div>
        {isCapturing && (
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

      {/* Single persistent <video> element so React never swaps DOM nodes and drops srcObject */}
      <video
        ref={videoRef}
        autoPlay
        muted
        playsInline
        aria-label="Camera preview"
        style={{
          display: isReady ? "block" : "none",
          width: "100%",
          maxHeight: "200px",
          objectFit: "cover",
          borderRadius: "var(--radius-sm)",
          background: "#090714",
        }}
      />

      {isReady ? (
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "0.5rem" }}>
          <span style={{ fontSize: "0.82rem", color: "var(--text-muted)" }}>
            Frames are resized in memory and never saved.
          </span>
          <button type="button" className="aura-btn aura-btn-secondary" onClick={onDisable} disabled={isCapturing}>
            <CameraOff size={15} aria-hidden="true" />
            Stop Camera
          </button>
        </div>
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
            <Camera size={16} aria-hidden="true" />
            {permission === "requesting" ? "Requesting Camera..." : "Enable Camera Preview"}
          </button>
        </div>
      )}
    </div>
  );
}
