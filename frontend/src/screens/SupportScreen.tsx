import { Link, useLocation } from "react-router-dom";
import { getFallbackResourcesForRegion } from "../api/client";
import { CrisisSupportPanel } from "../components/safety/CrisisSupportPanel";
import { useIntervention } from "../state/InterventionContext";
import { useSession } from "../state/SessionContext";

export function SupportScreen() {
  const { session } = useSession();
  const { crisisResources, persistentNegativeResources } = useIntervention();
  const location = useLocation();
  const isCrisisOverride = Boolean((location.state as { crisisOverride?: boolean } | null)?.crisisOverride) || Boolean(crisisResources);

  const resources =
    crisisResources ||
    persistentNegativeResources ||
    getFallbackResourcesForRegion(session?.region);

  return (
    <section aria-labelledby="support-heading" style={{ maxWidth: "740px", margin: "0 auto", display: "grid", gap: "1.25rem" }}>
      <h1 id="support-heading" className="sr-only">
        Safety and Support Resources
      </h1>

      <CrisisSupportPanel resources={resources} isCrisisOverride={isCrisisOverride} />

      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "0.75rem" }}>
        <Link to={session ? "/" : "/welcome"} className="aura-btn aura-btn-secondary">
          {session ? "Return Home" : "Back to Welcome"}
        </Link>
        {session && (
          <Link to="/settings" className="aura-btn aura-btn-secondary">
            Change Region in Settings
          </Link>
        )}
      </div>
    </section>
  );
}
