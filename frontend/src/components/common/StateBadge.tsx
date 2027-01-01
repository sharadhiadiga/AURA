import {
  BatteryLow,
  Compass,
  HelpCircle,
  Wind,
  Zap,
  type LucideIcon,
} from "lucide-react";

interface StateMeta {
  label: string;
  description: string;
  color: string;
  bg: string;
  borderStyle: "solid" | "dashed" | "dotted" | "double";
  Icon: LucideIcon;
}

const STATE_META: Record<string, StateMeta> = {
  stress: {
    label: "Stress",
    description: "Higher arousal with negative valence",
    color: "var(--state-stress)",
    bg: "var(--state-stress-bg)",
    borderStyle: "dashed",
    Icon: Zap,
  },
  calm: {
    label: "Calm",
    description: "Settled, positive-neutral affective state",
    color: "var(--state-calm)",
    bg: "var(--state-calm-bg)",
    borderStyle: "solid",
    Icon: Wind,
  },
  focus: {
    label: "Focus",
    description: "Alert, engaged positive-valence state",
    color: "var(--state-focus)",
    bg: "var(--state-focus-bg)",
    borderStyle: "double",
    Icon: Compass,
  },
  fatigue: {
    label: "Fatigue",
    description: "Low arousal / low energy state",
    color: "var(--state-fatigue)",
    bg: "var(--state-fatigue-bg)",
    borderStyle: "dotted",
    Icon: BatteryLow,
  },
  ambiguous: {
    label: "Unclear",
    description: "Mixed or below confidence gate; continuous V-A still used",
    color: "var(--state-ambiguous)",
    bg: "var(--state-ambiguous-bg)",
    borderStyle: "dashed",
    Icon: HelpCircle,
  },
};

export function StateBadge({
  state,
  showDescription = false,
}: {
  state: string;
  showDescription?: boolean;
}) {
  const key = state.toLowerCase();
  const meta = STATE_META[key] || STATE_META.ambiguous;
  const Icon = meta.Icon;

  return (
    <div style={{ display: "inline-flex", flexDirection: "column", gap: "0.25rem" }}>
      <span
        style={{
          display: "inline-flex",
          alignItems: "center",
          gap: "0.45rem",
          padding: "0.3rem 0.75rem",
          borderRadius: "var(--radius-pill)",
          background: meta.bg,
          color: meta.color,
          border: `1.5px ${meta.borderStyle} ${meta.color}`,
          fontWeight: 700,
          fontSize: "0.88rem",
          letterSpacing: "0.02em",
          width: "fit-content",
        }}
      >
        <Icon size={15} aria-hidden="true" />
        <span>{meta.label}</span>
      </span>
      {showDescription && (
        <span style={{ fontSize: "0.84rem", color: "var(--text-secondary)" }}>
          {meta.description}
        </span>
      )}
    </div>
  );
}
