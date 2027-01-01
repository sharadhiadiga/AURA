import { ExternalLink, HeartHandshake, PhoneCall } from "lucide-react";
import type { SupportResourcesOutput } from "../../types/api";

export function CrisisSupportPanel({
  resources,
  isCrisisOverride,
}: {
  resources: SupportResourcesOutput;
  isCrisisOverride: boolean;
}) {
  return (
    <div
      role="region"
      aria-label="Support resources"
      className="aura-card"
      style={{
        borderColor: isCrisisOverride ? "rgba(239, 68, 68, 0.5)" : "var(--border-strong)",
        background:
          "linear-gradient(155deg, rgba(124, 58, 237, 0.2) 0%, rgba(26, 20, 48, 0.96) 100%)",
        display: "grid",
        gap: "1rem",
      }}
    >
      <div style={{ display: "flex", alignItems: "center", gap: "0.6rem" }}>
        <HeartHandshake size={24} color="var(--accent-teal)" aria-hidden="true" />
        <h2 style={{ margin: 0, fontSize: "1.3rem" }}>
          {isCrisisOverride ? "Support & Immediate Resources" : "Support Resources"}
        </h2>
      </div>

      <p style={{ margin: 0, color: "var(--text-primary)" }}>
        {isCrisisOverride
          ? "It sounds like you may be going through a difficult moment. Music recommendations are paused so you can focus on reaching out to someone who can help."
          : "If you are experiencing persistent distress or would like to talk to someone, confidential support is available."}
      </p>

      <div
        className="aura-card-subtle"
        style={{ borderColor: "rgba(45, 212, 191, 0.35)", fontWeight: 600, fontSize: "0.92rem" }}
      >
        {resources.notice}
      </div>

      {resources.regional_resources.length > 0 && (
        <div style={{ display: "grid", gap: "0.5rem" }}>
          <h3 style={{ margin: 0, fontSize: "1rem", color: "var(--accent-lavender)" }}>
            Regional Support Lines
          </h3>
          <ul style={{ margin: 0, paddingLeft: "1.2rem", display: "grid", gap: "0.35rem" }}>
            {resources.regional_resources.map((item) => (
              <li key={item} style={{ display: "flex", alignItems: "center", gap: "0.45rem" }}>
                <PhoneCall size={14} color="var(--accent-teal)" aria-hidden="true" />
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      <div style={{ display: "grid", gap: "0.5rem" }}>
        <h3 style={{ margin: 0, fontSize: "1rem", color: "var(--accent-lavender)" }}>
          Global Directory
        </h3>
        <ul style={{ margin: 0, paddingLeft: "1.2rem", display: "grid", gap: "0.35rem" }}>
          {resources.global_resources.map((item) => (
            <li key={item}>
              {item.startsWith("http") ? (
                <a href={item} target="_blank" rel="noopener noreferrer" style={{ display: "inline-flex", alignItems: "center", gap: "0.35rem" }}>
                  <span>{item}</span>
                  <ExternalLink size={14} aria-hidden="true" />
                </a>
              ) : (
                <span>{item}</span>
              )}
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
