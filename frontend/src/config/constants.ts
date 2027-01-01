import type { SupportResourcesOutput } from "../types/api";

/** Mirrors backend/config.yaml limits and thresholds. */
export const BACKEND_LIMITS = {
  maxFrames: 6,
  maxAudioSeconds: 3,
  maxTextChars: 2000,
  maxFrameBytes: 204800,
  maxAudioBytes: 204800,
  maxCheckinBytes: 2097152,
  frameIntervalMs: 700,
  frameDimensionPx: 224,
  jpegQuality: 0.8,
  targetSampleRate: 16000,
} as const;

export const GATE_LIMITS = {
  default: 0.6,
  min: 0.5,
  max: 0.7,
} as const;

export const SUPPORTED_REGIONS = [
  { code: "GLOBAL", label: "Global (International Directory)" },
  { code: "IN", label: "India (Tele-MANAS + Global)" },
] as const;

export const FALLBACK_RESOURCES: Record<string, SupportResourcesOutput> = {
  GLOBAL: {
    notice: "AURA is not a medical service and is not a crisis service.",
    global_resources: ["https://findahelpline.com"],
    regional_resources: [],
  },
  IN: {
    notice: "AURA is not a medical service and is not a crisis service.",
    global_resources: ["https://findahelpline.com"],
    regional_resources: ["Tele-MANAS 14416 (verify before release)"],
  },
};

export const NON_CLINICAL_STATEMENT =
  "AURA estimates approximate affective states solely to select music and reflection activities. It is not a medical device and provides no diagnosis or treatment.";

export const MODEL_BIAS_DISCLOSURE =
  "Emotion models trained on acted or regionally skewed datasets can perform unevenly across people, lighting, accents, and cultures. Use the optional self-report slider whenever predictions feel off.";
