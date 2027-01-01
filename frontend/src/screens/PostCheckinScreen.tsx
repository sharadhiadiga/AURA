import { useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { CheckCircle2, Star } from "lucide-react";
import { completeIntervention, submitCheckin } from "../api/endpoints";
import { AudioCaptureCard } from "../components/checkin/AudioCaptureCard";
import { CameraCaptureCard } from "../components/checkin/CameraCaptureCard";
import { SelfReportSlider } from "../components/checkin/SelfReportSlider";
import { TextInputCard } from "../components/checkin/TextInputCard";
import { ErrorBanner } from "../components/common/ErrorBanner";
import { SimulatedBanner } from "../components/common/SimulatedBanner";
import { BACKEND_LIMITS } from "../config/constants";
import { useAudioCapture } from "../media/useAudioCapture";
import { useCameraCapture } from "../media/useCameraCapture";
import { useIntervention } from "../state/InterventionContext";
import { useSession } from "../state/SessionContext";

export function PostCheckinScreen() {
  const { session, clearSession } = useSession();
  const {
    sessionId,
    activeIntervention,
    setLatestCheckin,
    setLatestSummary,
    triggerCrisisSupport,
  } = useIntervention();
  const navigate = useNavigate();

  const consents = session?.consents;
  const camera = useCameraCapture(Boolean(consents?.camera));
  const audio = useAudioCapture(Boolean(consents?.microphone));

  const [text, setText] = useState("");
  const [srEnabled, setSrEnabled] = useState(false);
  const [srValence, setSrValence] = useState(0);
  const [srArousal, setSrArousal] = useState(0);
  const [rating, setRating] = useState<number>(4);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<unknown>(null);

  if (!session || !consents) return null;
  if (!activeIntervention) {
    return <Navigate to="/" replace />;
  }

  const canSubmit =
    !submitting &&
    (camera.permission === "ready" || audio.permission === "ready" || (consents.text && text.trim().length > 0));

  async function handleSubmit() {
    if (!session || !activeIntervention) return;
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
      camera.stopStream();
      audio.stopStream();

      const trimmedText = consents?.text ? text.trim() : "";
      if (frames.length === 0 && !audioFile && !trimmedText) {
        setError(new Error("Provide at least one consented input for your post-check-in."));
        return;
      }

      const formData = new FormData();
      formData.append("kind", "post");
      formData.append("session_id", sessionId);
      formData.append("intervention_id", activeIntervention.interventionId);
      frames.forEach((f) => formData.append("frames", f));
      if (audioFile) formData.append("audio", audioFile);
      if (trimmedText) formData.append("text", trimmedText);
      if (srEnabled) {
        formData.append("self_report", JSON.stringify({ valence: srValence, arousal: srArousal }));
      }

      const estimatedBytes =
        frames.reduce((acc, f) => acc + f.size, 0) +
        (audioFile ? audioFile.size : 0) +
        new Blob([trimmedText]).size;
      if (estimatedBytes > BACKEND_LIMITS.maxCheckinBytes) {
        setError(new Error("Post check-in payload exceeds the 2 MB backend limit."));
        return;
      }

      const postEvent = await submitCheckin(session.token, formData, clearSession);
      setLatestCheckin(postEvent);

      if (postEvent.safety.flag === "crisis_language") {
        triggerCrisisSupport(postEvent.resources ?? null);
        navigate("/support", { replace: true, state: { crisisOverride: true } });
        return;
      }

      const completion = await completeIntervention(
        session.token,
        activeIntervention.interventionId,
        { post_event_id: postEvent.event_id, rating },
        clearSession,
      );

      setLatestSummary({
        preEvent: activeIntervention.preEvent,
        postEvent,
        track: activeIntervention.track,
        target: activeIntervention.target,
        completion,
      });
      navigate("/summary");
    } catch (err) {
      setError(err);
    } finally {
      frames = [];
      audioFile = null;
      camera.stopStream();
      audio.stopStream();
      setSubmitting(false);
    }
  }

  return (
    <section aria-labelledby="post-heading" style={{ maxWidth: "820px", margin: "0 auto", display: "grid", gap: "1.15rem" }}>
      {activeIntervention.track.source === "SIMULATED" && (
        <SimulatedBanner
          title="SIMULATED INTERVENTION"
          message="This post-check-in is linked to a simulated track and will be kept separate from genuine preference metrics."
        />
      )}

      <div className="aura-card" style={{ display: "grid", gap: "1rem" }}>
        <div>
          <h1 id="post-heading" style={{ margin: "0 0 0.25rem", fontSize: "1.55rem" }}>
            Post-Check-in &amp; Rating
          </h1>
          <p style={{ margin: 0, color: "var(--text-secondary)", fontSize: "0.92rem" }}>
            Track: <strong>{activeIntervention.track.title}</strong>
          </p>
        </div>

        <div className="aura-card-subtle" style={{ display: "grid", gap: "0.5rem" }}>
          <div style={{ fontWeight: 600 }}>How helpful was this session? (1–5 stars)</div>
          <div role="radiogroup" aria-label="Session rating" style={{ display: "flex", gap: "0.45rem", flexWrap: "wrap" }}>
            {[1, 2, 3, 4, 5].map((star) => (
              <button
                key={star}
                type="button"
                role="radio"
                aria-checked={rating === star}
                onClick={() => setRating(star)}
                className={`aura-btn ${rating === star ? "aura-btn-teal" : "aura-btn-secondary"}`}
                style={{ padding: "0.45rem 0.85rem" }}
              >
                <Star size={15} fill={rating >= star ? "currentColor" : "none"} aria-hidden="true" />
                <span>{star}</span>
              </button>
            ))}
          </div>
        </div>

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
          <button type="button" className="aura-btn aura-btn-teal" disabled={!canSubmit} onClick={handleSubmit}>
            <CheckCircle2 size={18} aria-hidden="true" />
            <span>{submitting ? "Completing..." : "Submit Post-Check-in & Rating"}</span>
          </button>
        </div>
      </div>
    </section>
  );
}
