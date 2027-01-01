import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Activity, ShieldAlert } from "lucide-react";
import { submitCheckin } from "../api/endpoints";
import { AudioCaptureCard } from "../components/checkin/AudioCaptureCard";
import { CameraCaptureCard } from "../components/checkin/CameraCaptureCard";
import { SelfReportSlider } from "../components/checkin/SelfReportSlider";
import { TextInputCard } from "../components/checkin/TextInputCard";
import { ErrorBanner } from "../components/common/ErrorBanner";
import { BACKEND_LIMITS } from "../config/constants";
import { useAudioCapture } from "../media/useAudioCapture";
import { useCameraCapture } from "../media/useCameraCapture";
import { useIntervention } from "../state/InterventionContext";
import { useSession } from "../state/SessionContext";

export function CheckinScreen() {
  const { session, clearSession } = useSession();
  const { sessionId, setLatestCheckin, triggerCrisisSupport } = useIntervention();
  const navigate = useNavigate();

  const consents = session?.consents;
  const camera = useCameraCapture(Boolean(consents?.camera));
  const audio = useAudioCapture(Boolean(consents?.microphone));

  const [text, setText] = useState("");
  const [srEnabled, setSrEnabled] = useState(false);
  const [srValence, setSrValence] = useState(0);
  const [srArousal, setSrArousal] = useState(0);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<unknown>(null);

  if (!session || !consents) return null;

  const noCaptureConsented = !consents.camera && !consents.microphone && !consents.text;
  const canSubmit =
    !submitting &&
    !noCaptureConsented &&
    (camera.permission === "ready" || audio.permission === "ready" || (consents.text && text.trim().length > 0));

  async function handleSubmit() {
    if (!session) return;
    setError(null);
    setSubmitting(true);

    let frames: File[] = [];
    let audioFile: File | null = null;
    try {
      const [capturedFrames, recordedAudio] = await Promise.all([
        consents?.camera && camera.permission === "ready" ? camera.captureFrames(4) : Promise.resolve([]),
        consents?.microphone && audio.permission === "ready" ? audio.recordWav() : Promise.resolve(null),
      ]);
      frames = capturedFrames;
      audioFile = recordedAudio;

      // Immediately stop streams once capture completes
      camera.stopStream();
      audio.stopStream();

      const trimmedText = consents?.text ? text.trim() : "";
      if (frames.length === 0 && !audioFile && !trimmedText) {
        setError(new Error("Please enable camera/microphone or enter text before submitting."));
        return;
      }

      const formData = new FormData();
      formData.append("kind", "standalone");
      formData.append("session_id", sessionId);
      frames.forEach((f) => formData.append("frames", f));
      if (audioFile) {
        formData.append("audio", audioFile);
      }
      if (trimmedText) {
        formData.append("text", trimmedText);
      }
      if (srEnabled) {
        formData.append(
          "self_report",
          JSON.stringify({ valence: srValence, arousal: srArousal }),
        );
      }

      const estimatedBytes =
        frames.reduce((acc, f) => acc + f.size, 0) +
        (audioFile ? audioFile.size : 0) +
        new Blob([trimmedText]).size;
      if (estimatedBytes > BACKEND_LIMITS.maxCheckinBytes) {
        setError(new Error("Check-in payload exceeds the 2 MB backend limit."));
        return;
      }

      const res = await submitCheckin(session.token, formData, clearSession);
      setLatestCheckin(res);
      if (res.safety.flag === "crisis_language") {
        triggerCrisisSupport(res.resources ?? null);
        navigate("/support", { replace: true, state: { crisisOverride: true } });
        return;
      }
      navigate("/result");
    } catch (err) {
      setError(err);
    } finally {
      // Clear local media buffer references immediately
      frames = [];
      audioFile = null;
      camera.stopStream();
      audio.stopStream();
      setSubmitting(false);
    }
  }

  return (
    <section aria-labelledby="checkin-heading" style={{ maxWidth: "820px", margin: "0 auto", display: "grid", gap: "1.15rem" }}>
      <div className="aura-card" style={{ display: "grid", gap: "1rem" }}>
        <div>
          <h1 id="checkin-heading" style={{ margin: "0 0 0.35rem", fontSize: "1.55rem" }}>
            Emotional Check-in
          </h1>
          <p style={{ margin: 0, color: "var(--text-secondary)", fontSize: "0.94rem" }}>
            Only modalities you consented to are shown below. Media is processed in memory and
            discarded immediately.
          </p>
        </div>

        {noCaptureConsented && (
          <div className="aura-card-subtle" role="alert" style={{ display: "flex", alignItems: "center", gap: "0.6rem", color: "var(--warning)" }}>
            <ShieldAlert size={18} aria-hidden="true" />
            <span>All capture modalities are currently disabled. Enable at least one in Settings.</span>
          </div>
        )}

        <div className="aura-grid-2">
          {consents.camera && (
            <CameraCaptureCard
              videoRef={camera.videoRef}
              permission={camera.permission}
              errorMessage={camera.errorMessage}
              isCapturing={camera.isCapturing}
              onEnable={camera.requestCamera}
              onDisable={camera.stopStream}
            />
          )}
          {consents.microphone && (
            <AudioCaptureCard
              permission={audio.permission}
              errorMessage={audio.errorMessage}
              isRecording={audio.isRecording}
              level={audio.level}
              secondsLeft={audio.secondsLeft}
              onEnable={audio.requestMicrophone}
              onDisable={audio.stopStream}
            />
          )}
        </div>

        {consents.text && (
          <TextInputCard
            value={text}
            onChange={setText}
            storeTextConsented={consents.store_text}
          />
        )}

        <SelfReportSlider
          enabled={srEnabled}
          valence={srValence}
          arousal={srArousal}
          onToggle={setSrEnabled}
          onChange={(v, a) => {
            setSrValence(v);
            setSrArousal(a);
          }}
        />

        <ErrorBanner error={error} />

        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "0.75rem" }}>
          <button type="button" className="aura-btn aura-btn-secondary" onClick={() => navigate("/")} disabled={submitting}>
            Cancel
          </button>
          <button
            type="button"
            className="aura-btn aura-btn-teal"
            disabled={!canSubmit}
            onClick={handleSubmit}
          >
            <Activity size={18} aria-hidden="true" />
            <span>{submitting ? "Capturing & Analyzing..." : "Capture & Analyze"}</span>
          </button>
        </div>
      </div>
    </section>
  );
}
