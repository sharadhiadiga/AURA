import { useState } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { Camera, FileText, Lock, Mic } from "lucide-react";
import { ErrorBanner } from "../components/common/ErrorBanner";
import { useSession } from "../state/SessionContext";
import type { ConsentsPayload } from "../types/api";

export function ConsentScreen() {
  const { session, startSession } = useSession();
  const navigate = useNavigate();
  const location = useLocation();
  const ageConfirmed = Boolean((location.state as { ageConfirmed?: boolean } | null)?.ageConfirmed);

  const [consents, setConsents] = useState<ConsentsPayload>({
    camera: false,
    microphone: false,
    text: true,
    behavior: false,
    store_text: false,
    research_use: false,
  });
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<unknown>(null);

  if (session) {
    return <Navigate to="/" replace />;
  }
  if (!ageConfirmed) {
    return <Navigate to="/welcome" replace />;
  }

  const anyInputEnabled = consents.camera || consents.microphone || consents.text;

  async function handleStart() {
    setError(null);
    setSubmitting(true);
    try {
      await startSession(true, consents);
      navigate("/", { replace: true });
    } catch (err) {
      setError(err);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section aria-labelledby="consent-heading" style={{ maxWidth: "780px", margin: "1rem auto", display: "grid", gap: "1.25rem" }}>
      <div className="aura-card">
        <h1 id="consent-heading" style={{ marginTop: 0, fontSize: "1.6rem" }}>
          Choose What AURA Can Use
        </h1>
        <p style={{ color: "var(--text-secondary)" }}>
          Each sensor is strictly opt-in. Camera frames and voice audio are processed in memory and
          discarded immediately — never saved to disk or browser storage. You can change or revoke
          these at any time in Settings.
        </p>

        <div style={{ display: "grid", gap: "0.75rem", margin: "1.25rem 0" }}>
          <label className="aura-card-subtle" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "1rem", cursor: "pointer" }}>
            <span style={{ display: "flex", alignItems: "flex-start", gap: "0.7rem" }}>
              <Camera size={20} color="var(--accent-lavender)" aria-hidden="true" />
              <span>
                <strong>Camera (Facial Expression)</strong>
                <br />
                <span style={{ fontSize: "0.86rem", color: "var(--text-muted)" }}>
                  Up to 6 resized 224×224 JPEG frames per check-in; discarded right after inference.
                </span>
              </span>
            </span>
            <input
              type="checkbox"
              checked={consents.camera}
              onChange={(e) => setConsents((c) => ({ ...c, camera: e.target.checked }))}
              aria-label="Enable camera consent"
              style={{ width: "1.2rem", height: "1.2rem", accentColor: "var(--accent-teal)" }}
            />
          </label>

          <label className="aura-card-subtle" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "1rem", cursor: "pointer" }}>
            <span style={{ display: "flex", alignItems: "flex-start", gap: "0.7rem" }}>
              <Mic size={20} color="var(--accent-lavender)" aria-hidden="true" />
              <span>
                <strong>Microphone (Voice Tone)</strong>
                <br />
                <span style={{ fontSize: "0.86rem", color: "var(--text-muted)" }}>
                  3-second mono 16 kHz WAV clip; processed in memory and discarded.
                </span>
              </span>
            </span>
            <input
              type="checkbox"
              checked={consents.microphone}
              onChange={(e) => setConsents((c) => ({ ...c, microphone: e.target.checked }))}
              aria-label="Enable microphone consent"
              style={{ width: "1.2rem", height: "1.2rem", accentColor: "var(--accent-teal)" }}
            />
          </label>

          <label className="aura-card-subtle" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "1rem", cursor: "pointer" }}>
            <span style={{ display: "flex", alignItems: "flex-start", gap: "0.7rem" }}>
              <FileText size={20} color="var(--accent-lavender)" aria-hidden="true" />
              <span>
                <strong>Text Check-in</strong>
                <br />
                <span style={{ fontSize: "0.86rem", color: "var(--text-muted)" }}>
                  Optional short reflection (≤ 2,000 chars). Text itself is not stored unless you opt in below.
                </span>
              </span>
            </span>
            <input
              type="checkbox"
              checked={consents.text}
              onChange={(e) =>
                setConsents((c) => ({
                  ...c,
                  text: e.target.checked,
                  store_text: e.target.checked ? c.store_text : false,
                }))
              }
              aria-label="Enable text check-in consent"
              style={{ width: "1.2rem", height: "1.2rem", accentColor: "var(--accent-teal)" }}
            />
          </label>

          <div className="aura-card-subtle" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "1rem", opacity: 0.65 }}>
            <span>
              <strong>Typing Behaviour</strong>{" "}
              <span style={{ fontSize: "0.75rem", padding: "0.15rem 0.45rem", borderRadius: "var(--radius-pill)", border: "1px solid var(--border-strong)" }}>
                Stretch — Inactive in MVP
              </span>
              <br />
              <span style={{ fontSize: "0.84rem", color: "var(--text-muted)" }}>
                Reserved interface stub only; not collected in MVP.
              </span>
            </span>
            <input type="checkbox" checked={false} disabled aria-label="Typing behaviour (inactive in MVP)" />
          </div>
        </div>

        <h2 style={{ fontSize: "1.05rem", marginBottom: "0.6rem", display: "flex", alignItems: "center", gap: "0.45rem" }}>
          <Lock size={16} color="var(--accent-teal)" aria-hidden="true" />
          <span>Optional Data Preferences</span>
        </h2>

        <div style={{ display: "grid", gap: "0.65rem", marginBottom: "1.25rem" }}>
          <label className="aura-card-subtle" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "1rem", cursor: consents.text ? "pointer" : "not-allowed" }}>
            <span>
              <strong>Store my typed text in history</strong>
              <br />
              <span style={{ fontSize: "0.84rem", color: "var(--text-muted)" }}>
                Off by default. Crisis-flagged text is never stored regardless of this setting.
              </span>
            </span>
            <input
              type="checkbox"
              checked={consents.store_text}
              disabled={!consents.text}
              onChange={(e) => setConsents((c) => ({ ...c, store_text: e.target.checked }))}
              aria-label="Opt in to store typed text"
              style={{ width: "1.15rem", height: "1.15rem", accentColor: "var(--accent-teal)" }}
            />
          </label>

          <label className="aura-card-subtle" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "1rem", cursor: "pointer" }}>
            <span>
              <strong>Allow anonymized research CSV export</strong>
              <br />
              <span style={{ fontSize: "0.84rem", color: "var(--text-muted)" }}>
                Enables downloading your own de-identified study CSV in Settings.
              </span>
            </span>
            <input
              type="checkbox"
              checked={consents.research_use}
              onChange={(e) => setConsents((c) => ({ ...c, research_use: e.target.checked }))}
              aria-label="Allow anonymized research export"
              style={{ width: "1.15rem", height: "1.15rem", accentColor: "var(--accent-teal)" }}
            />
          </label>
        </div>

        {!anyInputEnabled && (
          <p style={{ color: "var(--warning)", fontSize: "0.9rem" }}>
            Enable at least one capture modality (Camera, Microphone, or Text) to perform check-ins.
          </p>
        )}

        <ErrorBanner error={error} />

        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginTop: "1rem", flexWrap: "wrap", gap: "0.75rem" }}>
          <button type="button" className="aura-btn aura-btn-secondary" onClick={() => navigate("/welcome")}>
            Back
          </button>
          <button
            type="button"
            className="aura-btn aura-btn-teal"
            disabled={submitting || !anyInputEnabled}
            onClick={handleStart}
          >
            {submitting ? "Creating pseudonymous session..." : "Confirm & Start AURA"}
          </button>
        </div>
      </div>
    </section>
  );
}
