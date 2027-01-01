import { useCallback, useEffect, useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { ArrowRight, Disc3, Music, Pause, Play, VolumeX, Wind } from "lucide-react";
import { AuraApiError } from "../api/client";
import { createIntervention, fetchAudioBlob, fetchRecommendations } from "../api/endpoints";
import { ErrorBanner } from "../components/common/ErrorBanner";
import { SimulatedBanner } from "../components/common/SimulatedBanner";
import { BoxBreathingTimer } from "../components/intervention/BoxBreathingTimer";
import { useIntervention } from "../state/InterventionContext";
import { useSession } from "../state/SessionContext";
import type { RecommendedTrack } from "../types/api";

export function PlayerScreen() {
  const { session, clearSession } = useSession();
  const { latestCheckin, setActiveIntervention, triggerCrisisSupport } = useIntervention();
  const navigate = useNavigate();

  const [tracks, setTracks] = useState<RecommendedTrack[]>([]);
  const [selected, setSelected] = useState<RecommendedTrack | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<unknown>(null);
  const [starting, setStarting] = useState(false);

  // Real authenticated audio object URL state (never used for SIMULATED tracks)
  const [audioObjectUrl, setAudioObjectUrl] = useState<string | null>(null);
  const [audioError, setAudioError] = useState<string | null>(null);
  const [audioLoading, setAudioLoading] = useState(false);

  // Optional reflection timer (separate from music playback)
  const [showReflection, setShowReflection] = useState(false);
  const [reflectionRunning, setReflectionRunning] = useState(false);
  const [reflectionSec, setReflectionSec] = useState(45);

  const loadRecommendations = useCallback(() => {
    if (!session || !latestCheckin) return;
    setLoading(true);
    setError(null);
    fetchRecommendations(session.token, latestCheckin.event_id, 5, clearSession)
      .then((res) => {
        setTracks(res.tracks);
        if (res.tracks.length > 0) {
          setSelected(res.tracks[0]);
        }
      })
      .catch((err) => {
        if (err instanceof AuraApiError && err.code === "safety_override") {
          triggerCrisisSupport(latestCheckin.resources ?? null);
          navigate("/support", { replace: true, state: { crisisOverride: true } });
          return;
        }
        setError(err);
      })
      .finally(() => setLoading(false));
  }, [session, latestCheckin, clearSession, triggerCrisisSupport, navigate]);

  useEffect(() => {
    loadRecommendations();
  }, [loadRecommendations]);

  // Authenticated audio blob fetch for genuine (non-SIMULATED) tracks with strict ObjectURL cleanup
  useEffect(() => {
    let activeUrl: string | null = null;
    let cancelled = false;

    setAudioError(null);
    setAudioObjectUrl((prev) => {
      if (prev) URL.revokeObjectURL(prev);
      return null;
    });

    if (!selected || selected.source === "SIMULATED" || !session) {
      return;
    }

    setAudioLoading(true);
    fetchAudioBlob(selected.audio_url, session.token, clearSession)
      .then((blob) => {
        if (cancelled) return;
        activeUrl = URL.createObjectURL(blob);
        setAudioObjectUrl(activeUrl);
      })
      .catch((err) => {
        if (cancelled) return;
        const msg = err instanceof AuraApiError ? err.message : "Audio stream is unavailable for this track.";
        setAudioError(msg);
      })
      .finally(() => {
        if (!cancelled) setAudioLoading(false);
      });

    return () => {
      cancelled = true;
      if (activeUrl) {
        URL.revokeObjectURL(activeUrl);
      }
    };
  }, [selected, session, clearSession]);

  // Separate optional 45s reflection timer
  useEffect(() => {
    if (!reflectionRunning) return;
    const id = window.setInterval(() => {
      setReflectionSec((s) => {
        if (s <= 1) {
          setReflectionRunning(false);
          return 0;
        }
        return s - 1;
      });
    }, 1000);
    return () => window.clearInterval(id);
  }, [reflectionRunning]);

  if (!latestCheckin) {
    return <Navigate to="/checkin" replace />;
  }
  if (latestCheckin.safety.flag === "crisis_language") {
    return <Navigate to="/support" replace state={{ crisisOverride: true }} />;
  }

  async function handleProceedToPostCheckin() {
    if (!session || !latestCheckin || !selected) return;
    setError(null);
    setStarting(true);
    try {
      const created = await createIntervention(
        session.token,
        {
          pre_event_id: latestCheckin.event_id,
          track_id: selected.track_id,
          target: latestCheckin.target,
          control: false,
        },
        clearSession,
      );
      setActiveIntervention({
        interventionId: created.intervention_id,
        preEvent: latestCheckin,
        track: selected,
        target: latestCheckin.target,
      });
      navigate("/post-checkin");
    } catch (err) {
      if (err instanceof AuraApiError && err.code === "safety_override") {
        triggerCrisisSupport(latestCheckin.resources ?? null);
        navigate("/support", { replace: true, state: { crisisOverride: true } });
        return;
      }
      setError(err);
    } finally {
      setStarting(false);
    }
  }

  const isSelectedSimulated = selected?.source === "SIMULATED";

  return (
    <section aria-labelledby="player-heading" style={{ display: "grid", gap: "1.25rem" }}>
      <div className="aura-card" style={{ display: "grid", gap: "1rem" }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "0.75rem" }}>
          <div>
            <h1 id="player-heading" style={{ margin: "0 0 0.25rem", fontSize: "1.55rem" }}>
              Music Recommendations
            </h1>
            <p style={{ margin: 0, color: "var(--text-secondary)", fontSize: "0.92rem" }}>
              Target: <strong>{latestCheckin.target.state}</strong> ({latestCheckin.target.mode})
            </p>
          </div>
          <button
            type="button"
            className="aura-btn aura-btn-secondary"
            onClick={() => setShowReflection((v) => !v)}
          >
            <Wind size={16} aria-hidden="true" />
            <span>{showReflection ? "Hide Reflection Tools" : "Optional Breathing / Reflection"}</span>
          </button>
        </div>

        <ErrorBanner error={error} onRetry={loadRecommendations} />

        {loading ? (
          <p role="status" style={{ color: "var(--text-muted)" }}>Loading recommendations...</p>
        ) : tracks.length === 0 ? (
          <p style={{ color: "var(--text-muted)" }}>No tracks available in the catalog yet.</p>
        ) : (
          <div className="aura-grid-2">
            <div style={{ display: "grid", gap: "0.65rem", alignContent: "start" }}>
              <h2 style={{ margin: 0, fontSize: "1rem", color: "var(--text-secondary)" }}>
                Ranked Tracks
              </h2>
              {tracks.map((track) => {
                const isSel = selected?.track_id === track.track_id;
                const isSim = track.source === "SIMULATED";
                return (
                  <button
                    key={track.track_id}
                    type="button"
                    onClick={() => setSelected(track)}
                    className="aura-card-subtle"
                    style={{
                      textAlign: "left",
                      cursor: "pointer",
                      borderColor: isSel ? "var(--accent-teal)" : "var(--border-subtle)",
                      background: isSel ? "rgba(45, 212, 191, 0.1)" : undefined,
                      display: "grid",
                      gap: "0.25rem",
                    }}
                  >
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem" }}>
                      <span style={{ fontWeight: 700, display: "inline-flex", alignItems: "center", gap: "0.4rem" }}>
                        <Music size={15} color="var(--accent-lavender)" aria-hidden="true" />
                        {track.title}
                      </span>
                      {isSim && (
                        <span
                          style={{
                            fontSize: "0.72rem",
                            fontWeight: 700,
                            padding: "0.15rem 0.5rem",
                            borderRadius: "var(--radius-pill)",
                            background: "var(--warning-bg)",
                            color: "var(--warning)",
                          }}
                        >
                          SIMULATED
                        </span>
                      )}
                    </div>
                    <div className="tabular-nums" style={{ fontSize: "0.82rem", color: "var(--text-secondary)" }}>
                      Score: {track.score.toFixed(2)} · {Math.round(track.bpm)} BPM · Cluster {track.style_cluster} · {Math.round(track.duration_s)}s
                    </div>
                  </button>
                );
              })}
            </div>

            {selected && (
              <div className="aura-card-subtle" style={{ display: "grid", gap: "0.9rem", alignContent: "start" }}>
                <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                  <Disc3 size={20} color="var(--accent-teal)" aria-hidden="true" />
                  <h2 style={{ margin: 0, fontSize: "1.1rem" }}>{selected.title}</h2>
                </div>

                {isSelectedSimulated ? (
                  <div style={{ display: "grid", gap: "0.75rem" }}>
                    <SimulatedBanner
                      title="SIMULATED TRACK — AUDIO UNAVAILABLE"
                      message="This catalog entry is a simulated placeholder (no real audio file exists). AURA will not play fake audio."
                    />
                    <div
                      className="aura-card-subtle"
                      style={{ display: "flex", alignItems: "center", gap: "0.6rem", color: "var(--text-secondary)" }}
                    >
                      <VolumeX size={18} aria-hidden="true" />
                      <span>Playable audio unavailable for simulated tracks.</span>
                    </div>
                  </div>
                ) : audioLoading ? (
                  <p role="status" style={{ color: "var(--text-muted)" }}>Loading authenticated audio stream...</p>
                ) : audioObjectUrl ? (
                  <audio controls src={audioObjectUrl} style={{ width: "100%" }}>
                    Your browser does not support audio playback.
                  </audio>
                ) : (
                  <div
                    role="status"
                    className="aura-card-subtle"
                    style={{ display: "flex", alignItems: "center", gap: "0.6rem", color: "var(--warning)" }}
                  >
                    <VolumeX size={18} aria-hidden="true" />
                    <span>{audioError || "Audio file is unavailable for this track."}</span>
                  </div>
                )}

                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "0.6rem", marginTop: "0.5rem" }}>
                  <Link to="/" className="aura-btn aura-btn-secondary">
                    Skip
                  </Link>
                  <button
                    type="button"
                    className="aura-btn aura-btn-teal"
                    disabled={starting}
                    onClick={handleProceedToPostCheckin}
                  >
                    <span>
                      {starting
                        ? "Starting..."
                        : isSelectedSimulated
                          ? "Continue to Post-Check-in (Simulated)"
                          : "Finish Listening & Rate"}
                    </span>
                    <ArrowRight size={17} aria-hidden="true" />
                  </button>
                </div>
              </div>
            )}
          </div>
        )}
      </div>

      {showReflection && (
        <div className="aura-card" style={{ display: "grid", gap: "1rem" }}>
          <div>
            <h2 style={{ margin: "0 0 0.25rem", fontSize: "1.15rem" }}>
              Optional Reflection &amp; Breathing (Non-Music Activity)
            </h2>
            <p style={{ margin: 0, fontSize: "0.86rem", color: "var(--text-muted)" }}>
              This optional timer is a self-guided reflection tool and is never counted as a completed music intervention.
            </p>
          </div>
          <div className="aura-grid-2">
            <BoxBreathingTimer />
            <div className="aura-card-subtle" style={{ display: "grid", gap: "0.75rem", justifyItems: "center", alignContent: "center" }}>
              <div style={{ fontWeight: 700 }}>Quiet Reflection Timer</div>
              <div className="tabular-nums" style={{ fontSize: "1.8rem", fontWeight: 700, color: "var(--accent-lavender)" }}>
                {reflectionSec}s
              </div>
              <div style={{ display: "flex", gap: "0.5rem" }}>
                <button
                  type="button"
                  className="aura-btn aura-btn-secondary"
                  onClick={() => setReflectionRunning((r) => !r)}
                >
                  {reflectionRunning ? <Pause size={15} aria-hidden="true" /> : <Play size={15} aria-hidden="true" />}
                  <span>{reflectionRunning ? "Pause" : "Start 45s Reflection"}</span>
                </button>
                <button
                  type="button"
                  className="aura-btn aura-btn-secondary"
                  onClick={() => {
                    setReflectionRunning(false);
                    setReflectionSec(45);
                  }}
                >
                  Reset
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
