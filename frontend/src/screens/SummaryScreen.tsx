import { Link, Navigate } from "react-router-dom";
import { BarChart3, CheckCircle2, Home, Info } from "lucide-react";
import { CircumplexPlot } from "../components/charts/CircumplexPlot";
import { SimulatedBanner } from "../components/common/SimulatedBanner";
import { StateBadge } from "../components/common/StateBadge";
import { useIntervention } from "../state/InterventionContext";

export function SummaryScreen() {
  const { latestSummary } = useIntervention();

  if (!latestSummary) {
    return <Navigate to="/" replace />;
  }

  const { preEvent, postEvent, track, target, completion } = latestSummary;
  const isSimulated = completion.simulated || preEvent.stub || postEvent.stub || track.source === "SIMULATED";

  return (
    <section aria-labelledby="summary-heading" style={{ display: "grid", gap: "1.25rem" }}>
      {isSimulated && (
        <SimulatedBanner
          title="SIMULATED INTERVENTION SUMMARY"
          message="This summary includes simulated predictions or tracks and is isolated from genuine user preferences and analytics."
        />
      )}

      <div className="aura-grid-2">
        <div className="aura-card" style={{ display: "grid", gap: "1rem", alignContent: "start" }}>
          <h1 id="summary-heading" style={{ margin: 0, fontSize: "1.55rem" }}>
            Intervention Summary
          </h1>

          <div
            className="aura-card-subtle"
            style={{
              display: "flex",
              alignItems: "center",
              gap: "0.65rem",
              borderColor: completion.helped ? "var(--accent-teal)" : "var(--border-strong)",
            }}
          >
            {completion.helped ? (
              <CheckCircle2 size={22} color="var(--accent-teal)" aria-hidden="true" />
            ) : (
              <Info size={22} color="var(--accent-lavender)" aria-hidden="true" />
            )}
            <div>
              <strong>{completion.helped ? "This helped shift your state." : "Didn't help this time."}</strong>
              <div style={{ fontSize: "0.86rem", color: "var(--text-secondary)" }}>
                {isSimulated
                  ? "Recorded in isolated simulated preference bucket."
                  : "AURA updated your preferences for future recommendations."}
              </div>
            </div>
          </div>

          <div className="aura-grid-2">
            <div className="aura-card-subtle">
              <div style={{ fontSize: "0.8rem", color: "var(--text-muted)", marginBottom: "0.35rem" }}>Before</div>
              <StateBadge state={preEvent.fused.state} />
            </div>
            <div className="aura-card-subtle">
              <div style={{ fontSize: "0.8rem", color: "var(--text-muted)", marginBottom: "0.35rem" }}>After</div>
              <StateBadge state={postEvent.fused.state} />
            </div>
          </div>

          <div className="aura-card-subtle tabular-nums" style={{ display: "grid", gap: "0.4rem", fontSize: "0.9rem" }}>
            <div>
              <strong>Raw Shift:</strong> ΔV {completion.delta.valence >= 0 ? "+" : ""}
              {completion.delta.valence.toFixed(2)} · ΔA {completion.delta.arousal >= 0 ? "+" : ""}
              {completion.delta.arousal.toFixed(2)}
            </div>
            <div>
              <strong>Effective Shift Toward Target:</strong> ΔV_eff {completion.effective.valence.toFixed(2)} · ΔA_eff{" "}
              {completion.effective.arousal.toFixed(2)}
            </div>
            <div>
              <strong>Reward Score:</strong> {completion.reward.toFixed(3)}
            </div>
          </div>
        </div>

        <div className="aura-card" style={{ display: "grid", justifyItems: "center", alignContent: "center" }}>
          <CircumplexPlot
            current={{ valence: preEvent.fused.valence, arousal: preEvent.fused.arousal, label: "Before" }}
            target={{ valence: target.valence, arousal: target.arousal, label: `Target (${target.state})` }}
            post={{ valence: postEvent.fused.valence, arousal: postEvent.fused.arousal, label: "After" }}
          />
        </div>
      </div>

      <div className="aura-card" style={{ display: "flex", gap: "0.75rem", flexWrap: "wrap" }}>
        <Link to="/" className="aura-btn aura-btn-teal">
          <Home size={17} aria-hidden="true" />
          <span>Back Home</span>
        </Link>
        <Link to="/dashboard" className="aura-btn aura-btn-secondary">
          <BarChart3 size={17} aria-hidden="true" />
          <span>View Dashboard</span>
        </Link>
      </div>
    </section>
  );
}
