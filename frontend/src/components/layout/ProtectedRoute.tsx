import { Navigate } from "react-router-dom";
import type { ReactNode } from "react";
import { useSession } from "../../state/SessionContext";

export function ProtectedRoute({ children }: { children: ReactNode }) {
  const { session, isValidating } = useSession();

  if (isValidating) {
    return (
      <div className="aura-card" role="status" style={{ textAlign: "center", padding: "2rem" }}>
        Validating session...
      </div>
    );
  }

  if (!session) {
    return <Navigate to="/welcome" replace />;
  }

  return <>{children}</>;
}
