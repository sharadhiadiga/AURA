import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { Activity, BarChart3, Flame, HeartHandshake, Settings } from "lucide-react";
import { fetchHistory } from "../api/endpoints";
import { ErrorBanner } from "../components/common/ErrorBanner";
import { SimulatedBanner } from "../components/common/SimulatedBanner";
import { StateBadge } from "../components/common/StateBadge";
import { useIntervention } from "../state/InterventionContext";
import { useSession } from "../state/SessionContext";
import type { HistoryEventItem } from "../types/api";

function computeStreakDays(events: HistoryEventItem[]): number {
  if (events.length === 0) return 0;
  const days = new Set(events.map((e) => e.ts.slice(0, 10)).filter(Boolean));
  const sorted = Array.from(days).sort().reverse();
  let streak = 0;
  const cursor = new Date(`${sorted[0]}T00:00:00Z`);
  for (const dayStr of sorted) {
    if (dayStr === cursor.toISOString().slice(0, 10)) {
      streak += 1;
      cursor.setUTCDate(cursor.getUTCDate() - 1);
    } else {
      break;
    }
  }
  return streak;
}

export function HomeScreen() {
  const { session, clearSession } = useSession();
  const { persistentNegativeActive, dismissPersistentNegative } = useIntervention();
  const [events, setEvents] = useState<HistoryEventItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<unknown>(null);

  const load = useCallback(() => {
    if (!session) return;
    setLoading(true);
    setError(null);
    fetchHistory(session.token, { limit: 60 }, clearSession)
      .then((res) => setEvents(res.events))
      .catch((err) => setError(err))
      .finally(() => setLoading(false));
  }, [session, clearSession]);

  useEffect(() => {
    load();
  }, [load]);

  const latest = events.length > 0 ? events[events.length - 1] : null;
  const streak = useMemo(() => computeStreakDays(events), [events]);

  return (
    <section aria-labelledby="home-heading" style={{ display: "grid", gap: "1.25rem" }}>
      {persistentNegativeActive && (
        <div
          role="status"
          className="aura-card"
          style={{
            borderColor: "rgba(196, 181, 253, 0.45)",
            background: "rgba(124, 58, 237, 0.16)",
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            flexWrap: "wrap",
            gap: "0.75rem",
          }}
        >
          <div>
            <strong>Supportive Note: </strong>
            <span>
              Your recent check-ins show a pattern of lower mood. You may find it helpful to
              connect with a trusted person or support service.
            </span>
          </div>
          <div style={{ display: "flex", gap: "0.5rem" }}>
            <Link to="/support" className="aura-btn aura-btn-teal">
              View Support Resources
            </Link>
            <button type="button" className="aura-btn aura-btn-secondary" onClick={dismissPersistentNegative}>
              Dismiss
            </button>
          </div>
        </div>
      )}

      <div
        className="aura-card"
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: "1.25rem",
          background:
            "linear-gradient(135deg, rgba(124, 58, 237, 0.22) 0%, rgba(26, 20, 48, 0.94) 65%)",
        }}
      >
        <div style={{ maxWidth: "560px" }}>
          <h1 id="home-heading" style={{ margin: "0 0 0.5rem", fontSize: "1.8rem" }}>
            Ready for a 3-second check-in?
          </h1>
          <p style={{ margin: 0, color: "var(--text-secondary)" }}>
            Sense your current affective state using your consented inputs and receive music
            tailored to your target mood.
          </p>
        </div>
        <Link to="/checkin" className="aura-btn aura-btn-teal" style={{ padding: "0.9rem 1.75rem", fontSize: "1.05rem" }}>
          <Activity size={20} aria-hidden="true" />
          <span>Check in</span>
        </Link>
      </div>

      <ErrorBanner error={error} onRetry={load} />

      <div className="aura-grid-2">
        <div className="aura-card">
          <h2 style={{ marginTop: 0, fontSize: "1.1rem", color: "var(--text-secondary)" }}>
            Last Check-in
          </h2>
          {loading ? (
            <p style={{ color: "var(--text-muted)" }}>Loading recent check-in...</p>
          ) : latest ? (
            <div style={{ display: "grid", gap: "0.75rem" }}>
              <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: "0.5rem" }}>
                <StateBadge state={latest.fused.state} showDescription />
                {latest.stub && (
                  <span
                    style={{
                      fontSize: "0.75rem",
                      padding: "0.2rem 0.55rem",
                      borderRadius: "var(--radius-pill)",
                      background: "var(--warning-bg)",
                      color: "var(--warning)",
                      fontWeight: 700,
                    }}
                  >
                    SIMULATED
                  </span>
                )}
              </div>
              <div className="tabular-nums" style={{ fontSize: "0.9rem", color: "var(--text-secondary)" }}>
                Valence: {latest.fused.valence.toFixed(2)} · Arousal: {latest.fused.arousal.toFixed(2)} ·
                Confidence: {Math.round(latest.fused.state_confidence * 100)}%
              </div>
              <div style={{ fontSize: "0.82rem", color: "var(--text-muted)" }}>
                Recorded: {new Date(latest.ts).toLocaleString()}
              </div>
              {latest.stub && (
                <SimulatedBanner message="Your latest check-in used simulated/stub inference and is excluded from genuine dashboard insights." />
              )}
            </div>
          ) : (
            <p style={{ color: "var(--text-muted)", margin: 0 }}>
              No check-ins yet. Start your first check-in above to establish a baseline.
            </p>
          )}
        </div>

        <div className="aura-card" style={{ display: "grid", gap: "1rem", alignContent: "space-between" }}>
          <div>
            <h2 style={{ marginTop: 0, fontSize: "1.1rem", color: "var(--text-secondary)" }}>
              Check-in Streak &amp; Quick Links
            </h2>
            <div style={{ display: "flex", alignItems: "center", gap: "0.65rem", fontSize: "1.5rem", fontWeight: 700 }}>
              <Flame size={24} color="var(--accent-teal)" aria-hidden="true" />
              <span className="tabular-nums">{streak}</span>
              <span style={{ fontSize: "1rem", fontWeight: 500, color: "var(--text-secondary)" }}>
                {streak === 1 ? "day" : "days"}
              </span>
            </div>
          </div>

          <div style={{ display: "flex", gap: "0.6rem", flexWrap: "wrap" }}>
            <Link to="/dashboard" className="aura-btn aura-btn-secondary">
              <BarChart3 size={16} aria-hidden="true" />
              <span>Dashboard</span>
            </Link>
            <Link to="/settings" className="aura-btn aura-btn-secondary">
              <Settings size={16} aria-hidden="true" />
              <span>Settings</span>
            </Link>
            <Link to="/support" className="aura-btn aura-btn-secondary">
              <HeartHandshake size={16} aria-hidden="true" />
              <span>Support</span>
            </Link>
          </div>
        </div>
      </div>
    </section>
  );
}
