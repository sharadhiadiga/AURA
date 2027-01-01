interface Point {
  valence: number;
  arousal: number;
  label: string;
}

interface CircumplexPlotProps {
  current: Point;
  target?: Point | null;
  post?: Point | null;
}

const SIZE = 320;
const PAD = 34;
const INNER = SIZE - PAD * 2;

function toSvgX(v: number): number {
  const clamped = Math.max(-1, Math.min(1, v));
  return PAD + ((clamped + 1) / 2) * INNER;
}

function toSvgY(a: number): number {
  const clamped = Math.max(-1, Math.min(1, a));
  return PAD + ((1 - clamped) / 2) * INNER;
}

export function CircumplexPlot({ current, target, post }: CircumplexPlotProps) {
  const cx = toSvgX(current.valence);
  const cy = toSvgY(current.arousal);
  const tx = target ? toSvgX(target.valence) : null;
  const ty = target ? toSvgY(target.arousal) : null;
  const px = post ? toSvgX(post.valence) : null;
  const py = post ? toSvgY(post.arousal) : null;

  return (
    <figure style={{ margin: 0, display: "grid", gap: "0.5rem", justifyItems: "center" }}>
      <svg
        viewBox={`0 0 ${SIZE} ${SIZE}`}
        role="img"
        aria-label={`Valence-Arousal circumplex plot. ${current.label}: valence ${current.valence.toFixed(2)}, arousal ${current.arousal.toFixed(2)}.`}
        style={{ width: "100%", maxWidth: "320px", height: "auto" }}
      >
        <defs>
          <marker id="aura-arrow" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto">
            <path d="M0,0 L6,3 L0,6 Z" fill="#2dd4bf" />
          </marker>
        </defs>

        {/* Background */}
        <rect x={PAD} y={PAD} width={INNER} height={INNER} rx={12} fill="#140f26" stroke="rgba(196,181,253,0.28)" />

        {/* TRD §8.2 shaded regions */}
        {/* Stress: V < -0.1, A > 0.2 */}
        <rect
          x={toSvgX(-1)}
          y={toSvgY(1)}
          width={toSvgX(-0.1) - toSvgX(-1)}
          height={toSvgY(0.2) - toSvgY(1)}
          fill="rgba(251, 191, 36, 0.13)"
        />
        {/* Focus: V > 0.1, A > 0.2 */}
        <rect
          x={toSvgX(0.1)}
          y={toSvgY(1)}
          width={toSvgX(1) - toSvgX(0.1)}
          height={toSvgY(0.2) - toSvgY(1)}
          fill="rgba(167, 139, 250, 0.16)"
        />
        {/* Calm: V > 0.1, -0.2 <= A <= 0.2 */}
        <rect
          x={toSvgX(0.1)}
          y={toSvgY(0.2)}
          width={toSvgX(1) - toSvgX(0.1)}
          height={toSvgY(-0.2) - toSvgY(0.2)}
          fill="rgba(45, 212, 191, 0.15)"
        />
        {/* Fatigue: A < -0.2 */}
        <rect
          x={toSvgX(-1)}
          y={toSvgY(-0.2)}
          width={INNER}
          height={toSvgY(-1) - toSvgY(-0.2)}
          fill="rgba(148, 163, 184, 0.14)"
        />

        {/* Axes */}
        <line x1={PAD} y1={toSvgY(0)} x2={PAD + INNER} y2={toSvgY(0)} stroke="rgba(203,191,248,0.35)" strokeDasharray="3 3" />
        <line x1={toSvgX(0)} y1={PAD} x2={toSvgX(0)} y2={PAD + INNER} stroke="rgba(203,191,248,0.35)" strokeDasharray="3 3" />

        {/* Region labels */}
        <text x={toSvgX(-0.55)} y={toSvgY(0.65)} fill="#fbbf24" fontSize="11" fontWeight="700" textAnchor="middle">
          STRESS
        </text>
        <text x={toSvgX(0.55)} y={toSvgY(0.65)} fill="#a78bfa" fontSize="11" fontWeight="700" textAnchor="middle">
          FOCUS
        </text>
        <text x={toSvgX(0.55)} y={toSvgY(0.0)} fill="#2dd4bf" fontSize="11" fontWeight="700" textAnchor="middle">
          CALM
        </text>
        <text x={toSvgX(0.0)} y={toSvgY(-0.6)} fill="#94a3b8" fontSize="11" fontWeight="700" textAnchor="middle">
          FATIGUE
        </text>

        {/* Axis edge captions */}
        <text x={SIZE / 2} y={18} fill="#cbbff8" fontSize="10" textAnchor="middle">
          + Arousal (Energized)
        </text>
        <text x={SIZE / 2} y={SIZE - 10} fill="#cbbff8" fontSize="10" textAnchor="middle">
          - Arousal (Low Energy)
        </text>
        <text x={14} y={SIZE / 2} fill="#cbbff8" fontSize="10" textAnchor="middle" transform={`rotate(-90 14 ${SIZE / 2})`}>
          - Valence
        </text>
        <text x={SIZE - 14} y={SIZE / 2} fill="#cbbff8" fontSize="10" textAnchor="middle" transform={`rotate(90 ${SIZE - 14} ${SIZE / 2})`}>
          + Valence
        </text>

        {/* Pre -> Post vector arrow when summary is shown */}
        {px !== null && py !== null ? (
          <line
            x1={cx}
            y1={cy}
            x2={px}
            y2={py}
            stroke="#2dd4bf"
            strokeWidth="2.5"
            markerEnd="url(#aura-arrow)"
          />
        ) : tx !== null && ty !== null ? (
          <line
            x1={cx}
            y1={cy}
            x2={tx}
            y2={ty}
            stroke="#c4b5fd"
            strokeWidth="1.8"
            strokeDasharray="4 4"
          />
        ) : null}

        {/* Target marker */}
        {tx !== null && ty !== null && (
          <g>
            <circle cx={tx} cy={ty} r={6} fill="none" stroke="#c4b5fd" strokeWidth="2" />
            <text x={tx} y={ty - 10} fill="#c4b5fd" fontSize="10" textAnchor="middle">
              {target?.label || "Target"}
            </text>
          </g>
        )}

        {/* Current / Pre marker */}
        <circle cx={cx} cy={cy} r={7} fill="#f5f3ff" stroke="#7c3aed" strokeWidth="2.5" />
        <text x={cx} y={cy + 18} fill="#f5f3ff" fontSize="10" fontWeight="700" textAnchor="middle">
          {current.label}
        </text>

        {/* Post marker */}
        {px !== null && py !== null && (
          <g>
            <circle cx={px} cy={py} r={7} fill="#2dd4bf" stroke="#091318" strokeWidth="2" />
            <text x={px} y={py - 11} fill="#2dd4bf" fontSize="10" fontWeight="700" textAnchor="middle">
              {post?.label || "After"}
            </text>
          </g>
        )}
      </svg>
      <figcaption style={{ fontSize: "0.8rem", color: "var(--text-muted)", textAlign: "center" }}>
        Russell&apos;s Circumplex Model (Valence −1..+1, Arousal −1..+1)
      </figcaption>
    </figure>
  );
}
