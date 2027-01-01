import { useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { ArrowRight, ShieldCheck, Sparkles } from "lucide-react";
import { MODEL_BIAS_DISCLOSURE, NON_CLINICAL_STATEMENT } from "../config/constants";
import { useSession } from "../state/SessionContext";

export function WelcomeScreen() {
  const { session } = useSession();
  const navigate = useNavigate();
  const [ageConfirmed, setAgeConfirmed] = useState(false);

  if (session) {
    return <Navigate to="/" replace />;
  }

  return (
    <section
      aria-labelledby="welcome-heading"
      style={{ maxWidth: "740px", margin: "1.5rem auto", display: "grid", gap: "1.25rem" }}
    >
      <div className="aura-card" style={{ padding: "2rem" }}>
        <div
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: "0.45rem",
            padding: "0.3rem 0.8rem",
            borderRadius: "var(--radius-pill)",
            background: "var(--accent-teal-soft)",
            color: "var(--accent-teal)",
            fontSize: "0.82rem",
            fontWeight: 600,
            marginBottom: "1rem",
          }}
        >
          <Sparkles size={14} aria-hidden="true" />
          <span>Privacy-First Affective Music Companion</span>
        </div>

        <h1 id="welcome-heading" style={{ margin: "0 0 0.75rem", fontSize: "2rem", lineHeight: 1.2 }}>
          Check in with your mood, find music that helps you shift
        </h1>
        <p style={{ color: "var(--text-secondary)", margin: "0 0 1.25rem", fontSize: "1.02rem" }}>
          AURA combines optional face, voice, and text signals to estimate your approximate valence
          and arousal state, recommend calming or energizing music, and learn what works for you.
        </p>

        <div className="aura-card-subtle" style={{ display: "grid", gap: "0.6rem", marginBottom: "1.25rem" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", fontWeight: 600 }}>
            <ShieldCheck size={18} color="var(--accent-teal)" aria-hidden="true" />
            <span>Important Boundaries &amp; Transparency</span>
          </div>
          <p style={{ margin: 0, fontSize: "0.92rem", color: "var(--text-secondary)" }}>
            {NON_CLINICAL_STATEMENT}
          </p>
          <p style={{ margin: 0, fontSize: "0.88rem", color: "var(--text-muted)" }}>
            {MODEL_BIAS_DISCLOSURE}
          </p>
        </div>

        <label
          style={{
            display: "flex",
            alignItems: "flex-start",
            gap: "0.75rem",
            padding: "0.9rem 1rem",
            borderRadius: "var(--radius-md)",
            border: "1px solid var(--border-strong)",
            background: "rgba(124, 58, 237, 0.08)",
            cursor: "pointer",
            marginBottom: "1.25rem",
          }}
        >
          <input
            type="checkbox"
            checked={ageConfirmed}
            onChange={(e) => setAgeConfirmed(e.target.checked)}
            style={{ width: "1.15rem", height: "1.15rem", marginTop: "0.2rem", accentColor: "var(--accent-teal)" }}
          />
          <span>
            <strong>I confirm that I am 18 years of age or older</strong> and understand that AURA is
            not a medical or crisis service.
          </span>
        </label>

        <button
          type="button"
          className="aura-btn aura-btn-teal"
          disabled={!ageConfirmed}
          onClick={() => navigate("/consent", { state: { ageConfirmed: true } })}
        >
          <span>Continue to Sensor Consent</span>
          <ArrowRight size={17} aria-hidden="true" />
        </button>
      </div>
    </section>
  );
}
