import { useEffect, useState, type ReactNode } from "react";
import { NavLink } from "react-router-dom";
import {
  Activity,
  BarChart3,
  HeartHandshake,
  Home,
  Settings,
  Sparkles,
  WifiOff,
} from "lucide-react";
import { isDevMockEnabled } from "../../api/client";
import { fetchHealth } from "../../api/endpoints";
import { NON_CLINICAL_STATEMENT } from "../../config/constants";
import { useSession } from "../../state/SessionContext";

export function AppShell({ children }: { children: ReactNode }) {
  const { session } = useSession();
  const mockActive = isDevMockEnabled();
  const [apiReachable, setApiReachable] = useState<boolean>(true);

  useEffect(() => {
    let cancelled = false;
    fetchHealth()
      .then(() => {
        if (!cancelled) setApiReachable(true);
      })
      .catch(() => {
        if (!cancelled) setApiReachable(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <div style={{ minHeight: "100vh", display: "flex", flexDirection: "column" }}>
      {mockActive && (
        <div
          role="status"
          style={{
            background: "rgba(245, 158, 11, 0.2)",
            borderBottom: "1px solid rgba(252, 211, 77, 0.45)",
            color: "var(--warning)",
            padding: "0.45rem 1rem",
            textAlign: "center",
            fontSize: "0.84rem",
            fontWeight: 600,
          }}
        >
          DEV MOCK API ACTIVE — Predictions, recommendations, and tracks are SIMULATED (no real backend/ML).
        </div>
      )}

      {!apiReachable && !mockActive && (
        <div
          role="alert"
          style={{
            background: "var(--danger-bg)",
            borderBottom: "1px solid rgba(239, 68, 68, 0.45)",
            color: "var(--danger)",
            padding: "0.5rem 1rem",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            gap: "0.5rem",
            fontSize: "0.88rem",
          }}
        >
          <WifiOff size={16} aria-hidden="true" />
          <span>Backend API unreachable at /health. Start FastAPI or use dev mock mode.</span>
        </div>
      )}

      <header
        style={{
          borderBottom: "1px solid var(--border-subtle)",
          background: "rgba(13, 10, 26, 0.78)",
          backdropFilter: "blur(12px)",
          position: "sticky",
          top: 0,
          zIndex: 30,
        }}
      >
        <div
          style={{
            maxWidth: "1120px",
            margin: "0 auto",
            padding: "0.8rem 1.25rem",
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            flexWrap: "wrap",
            gap: "0.75rem",
          }}
        >
          <NavLink
            to={session ? "/" : "/welcome"}
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: "0.55rem",
              textDecoration: "none",
              color: "var(--text-primary)",
              fontWeight: 700,
              fontSize: "1.1rem",
              letterSpacing: "0.04em",
            }}
          >
            <Sparkles size={20} color="var(--accent-teal)" aria-hidden="true" />
            <span>AURA</span>
          </NavLink>

          {session && (
            <nav aria-label="Main navigation" style={{ display: "flex", gap: "0.35rem", flexWrap: "wrap" }}>
              {[
                { to: "/", label: "Home", Icon: Home },
                { to: "/checkin", label: "Check in", Icon: Activity },
                { to: "/dashboard", label: "Dashboard", Icon: BarChart3 },
                { to: "/settings", label: "Settings", Icon: Settings },
                { to: "/support", label: "Support", Icon: HeartHandshake },
              ].map(({ to, label, Icon }) => (
                <NavLink
                  key={to}
                  to={to}
                  end={to === "/"}
                  style={({ isActive }) => ({
                    display: "inline-flex",
                    alignItems: "center",
                    gap: "0.35rem",
                    padding: "0.42rem 0.82rem",
                    borderRadius: "var(--radius-pill)",
                    textDecoration: "none",
                    fontSize: "0.88rem",
                    fontWeight: 600,
                    color: isActive ? "#091318" : "var(--text-secondary)",
                    background: isActive ? "var(--accent-teal)" : "transparent",
                    border: isActive ? "1px solid transparent" : "1px solid var(--border-subtle)",
                  })}
                >
                  <Icon size={15} aria-hidden="true" />
                  <span>{label}</span>
                </NavLink>
              ))}
            </nav>
          )}
        </div>
      </header>

      <main
        style={{
          flex: 1,
          width: "100%",
          maxWidth: "1120px",
          margin: "0 auto",
          padding: "1.5rem 1.25rem 2.5rem",
        }}
      >
        {children}
      </main>

      <footer
        style={{
          borderTop: "1px solid var(--border-subtle)",
          padding: "1rem 1.25rem",
          textAlign: "center",
          fontSize: "0.8rem",
          color: "var(--text-muted)",
        }}
      >
        <div style={{ maxWidth: "900px", margin: "0 auto" }}>{NON_CLINICAL_STATEMENT}</div>
      </footer>
    </div>
  );
}
