import { useCallback, useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { fetchHistory, fetchInsights } from "../api/endpoints";
import { ErrorBanner } from "../components/common/ErrorBanner";
import { SimulatedBanner } from "../components/common/SimulatedBanner";
import { StateBadge } from "../components/common/StateBadge";
import { useSession } from "../state/SessionContext";
import type { HistoryEventItem, InsightsResponse } from "../types/api";

export function DashboardScreen() {
  const { session, clearSession } = useSession();
  const [insights, setInsights] = useState<InsightsResponse | null>(null);
  const [history, setHistory] = useState<HistoryEventItem[]>([]);
  const [fromDate, setFromDate] = useState("");
  const [toDate, setToDate] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<unknown>(null);

  const load = useCallback(() => {
    if (!session) return;
    setLoading(true);
    setError(null);
    const fromIso = fromDate ? `${fromDate}T00:00:00Z` : undefined;
    const toIso = toDate ? `${toDate}T23:59:59Z` : undefined;

    Promise.all([
      fetchInsights(session.token, clearSession),
      fetchHistory(session.token, { from: fromIso, to: toIso, limit: 100 }, clearSession),
    ])
      .then(([ins, hist]) => {
        setInsights(ins);
        setHistory(hist.events);
      })
      .catch((err) => setError(err))
      .finally(() => setLoading(false));
  }, [session, fromDate, toDate, clearSession]);

  useEffect(() => {
    load();
  }, [load]);

  const distributionData = insights
    ? Object.entries(insights.state_distribution).map(([name, bucket]) => ({
        state: name,
        count: bucket.count,
      }))
    : [];

  return (
    <section aria-labelledby="dashboard-heading" style={{ display: "grid", gap: "1.25rem" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "0.75rem" }}>
        <h1 id="dashboard-heading" style={{ margin: 0, fontSize: "1.65rem" }}>
          Insights &amp; History
        </h1>
        <div style={{ display: "flex", gap: "0.6rem", flexWrap: "wrap", alignItems: "center" }}>
          <label style={{ fontSize: "0.85rem", display: "flex", alignItems: "center", gap: "0.35rem" }}>
            <span>From</span>
            <input
              type="date"
              value={fromDate}
              onChange={(e) => setFromDate(e.target.value)}
              style={{ background: "var(--bg-surface-solid)", border: "1px solid var(--border-strong)", borderRadius: "var(--radius-sm)", padding: "0.35rem 0.5rem" }}
            />
          </label>
          <label style={{ fontSize: "0.85rem", display: "flex", alignItems: "center", gap: "0.35rem" }}>
            <span>To</span>
            <input
              type="date"
              value={toDate}
              onChange={(e) => setToDate(e.target.value)}
              style={{ background: "var(--bg-surface-solid)", border: "1px solid var(--border-strong)", borderRadius: "var(--radius-sm)", padding: "0.35rem 0.5rem" }}
            />
          </label>
        </div>
      </div>

      <ErrorBanner error={error} onRetry={load} />

      {insights &&
        (insights.simulated_events_excluded > 0 ||
          insights.simulated_interventions_excluded > 0 ||
          insights.crisis_fallback_events_excluded > 0) && (
          <SimulatedBanner
            title="SIMULATED / FALLBACK DATA ISOLATED"
            message={`Excluded ${insights.simulated_events_excluded} simulated check-ins, ${insights.simulated_interventions_excluded} simulated interventions, and ${insights.crisis_fallback_events_excluded} crisis fallback events from genuine analytics below.`}
          />
        )}

      {loading ? (
        <div className="aura-card" role="status">Loading dashboard insights...</div>
      ) : insights ? (
        <>
          <div className="aura-grid-2">
            <div className="aura-card">
              <h2 style={{ marginTop: 0, fontSize: "1.1rem" }}>7-Day Valence, Arousal &amp; Stress</h2>
              {insights.total_events === 0 ? (
                <p style={{ color: "var(--text-muted)" }}>
                  No genuine (non-simulated) check-ins recorded in the last 7 days yet.
                </p>
              ) : (
                <div style={{ width: "100%", height: "250px" }}>
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={insights.stress_trend_7d}>
                      <CartesianGrid stroke="rgba(196,181,253,0.12)" />
                      <XAxis dataKey="date" stroke="#cbbff8" fontSize={11} />
                      <YAxis domain={[-1, 1]} stroke="#cbbff8" fontSize={11} />
                      <Tooltip />
                      <Legend />
                      <Line type="monotone" dataKey="mean_valence" name="Valence" stroke="#2dd4bf" strokeWidth={2} />
                      <Line type="monotone" dataKey="mean_arousal" name="Arousal" stroke="#c4b5fd" strokeWidth={2} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>

            <div className="aura-card">
              <h2 style={{ marginTop: 0, fontSize: "1.1rem" }}>State Distribution</h2>
              {insights.total_events === 0 ? (
                <p style={{ color: "var(--text-muted)" }}>
                  State distribution will populate once genuine check-ins are recorded.
                </p>
              ) : (
                <div style={{ width: "100%", height: "250px" }}>
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={distributionData}>
                      <CartesianGrid stroke="rgba(196,181,253,0.12)" />
                      <XAxis dataKey="state" stroke="#cbbff8" fontSize={12} />
                      <YAxis allowDecimals={false} stroke="#cbbff8" fontSize={12} />
                      <Tooltip />
                      <Bar dataKey="count" name="Events" fill="#7c3aed" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>
          </div>

          <div className="aura-grid-2">
            <div className="aura-card">
              <h2 style={{ marginTop: 0, fontSize: "1.1rem" }}>What Helps You (Top Music Clusters)</h2>
              {insights.top_clusters.length === 0 ? (
                <p style={{ color: "var(--text-muted)", margin: 0 }}>
                  Complete genuine music interventions to see which style clusters yield the highest reward.
                </p>
              ) : (
                <ul style={{ margin: 0, paddingLeft: "1.1rem", display: "grid", gap: "0.45rem" }}>
                  {insights.top_clusters.map((c) => (
                    <li key={String(c.style_cluster)} className="tabular-nums">
                      Cluster {c.style_cluster} — Mean reward: {c.mean_reward.toFixed(2)} ({c.count} sessions)
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="aura-card">
              <h2 style={{ marginTop: 0, fontSize: "1.1rem" }}>Recent Check-in History</h2>
              {history.length === 0 ? (
                <p style={{ color: "var(--text-muted)", margin: 0 }}>No check-in events found for this range.</p>
              ) : (
                <div style={{ display: "grid", gap: "0.55rem", maxHeight: "280px", overflowY: "auto" }}>
                  {history
                    .slice()
                    .reverse()
                    .map((evt) => (
                      <div
                        key={evt.event_id}
                        className="aura-card-subtle"
                        style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "0.5rem" }}
                      >
                        <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                          <StateBadge state={evt.fused.state} />
                          {evt.stub && (
                            <span style={{ fontSize: "0.72rem", color: "var(--warning)", fontWeight: 700 }}>
                              SIMULATED
                            </span>
                          )}
                        </div>
                        <div className="tabular-nums" style={{ fontSize: "0.82rem", color: "var(--text-secondary)" }}>
                          V {evt.fused.valence.toFixed(2)} · A {evt.fused.arousal.toFixed(2)} ·{" "}
                          {new Date(evt.ts).toLocaleString()}
                        </div>
                      </div>
                    ))}
                </div>
              )}
            </div>
          </div>
        </>
      ) : null}
    </section>
  );
}
