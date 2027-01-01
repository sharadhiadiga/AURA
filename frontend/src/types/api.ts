/**
 * Exact TypeScript contracts matching backend/app/schemas/*.py (TRD §13).
 * Never invent response fields or endpoints.
 */

export type EmotionLabel =
  | "neutral"
  | "happy"
  | "sad"
  | "angry"
  | "fear"
  | "disgust"
  | "surprise"
  | "calm";

export type AffectiveState = "stress" | "calm" | "focus" | "fatigue" | "ambiguous";

export type CheckinKind = "pre" | "post" | "standalone";

export interface ErrorResponse {
  error: {
    code: string;
    message: string;
  };
}

export interface ConsentsPayload {
  camera: boolean;
  microphone: boolean;
  text: boolean;
  behavior: boolean;
  store_text: boolean;
  research_use: boolean;
}

export interface AuthStartRequest {
  age_confirmed_18_plus: boolean;
  consents: ConsentsPayload;
}

export interface AuthStartResponse {
  user_id: string;
  token: string;
}

export interface SettingsUpdateRequest {
  region?: string | null;
  gate_override?: number | null;
}

export interface SettingsUpdateResponse {
  region: string;
  gate: number;
}

export interface SelfReportInput {
  valence: number;
  arousal: number;
}

export interface ModalityOutput {
  probs: Record<string, number>;
  confidence: number;
  va?: number[] | null;
  stub: boolean;
}

export interface SupportResourcesOutput {
  notice: string;
  global_resources: string[];
  regional_resources: string[];
}

export interface FusedOutput {
  valence: number;
  arousal: number;
  state: AffectiveState | string;
  state_confidence: number;
  ambiguous: boolean;
}

export interface TargetOutput {
  mode: "regulate" | "maintain" | string;
  state: string;
  valence: number;
  arousal: number;
}

export interface SafetyOutput {
  flag: "crisis_language" | "persistent_negative" | null;
  show_support: boolean;
}

export interface CheckinResponse {
  event_id: string;
  modalities: {
    face?: ModalityOutput | null;
    speech?: ModalityOutput | null;
    text?: ModalityOutput | null;
    [key: string]: ModalityOutput | null | undefined;
  };
  skipped: string[];
  weights: Record<string, number>;
  fused: FusedOutput;
  target: TargetOutput;
  safety: SafetyOutput;
  resources?: SupportResourcesOutput | null;
  stub: boolean;
}

export interface RecommendedTrack {
  track_id: string;
  title: string;
  score: number;
  base: number;
  prior: number;
  bpm: number;
  style_cluster: number | string;
  duration_s: number;
  audio_url: string;
  valence: number;
  arousal: number;
  source: string;
}

export interface RecommendationsResponse {
  tracks: RecommendedTrack[];
}

export interface InterventionCreateRequest {
  pre_event_id: string;
  track_id: string;
  target: TargetOutput;
  control?: boolean;
}

export interface InterventionCreateResponse {
  intervention_id: string;
}

export interface InterventionCompleteRequest {
  post_event_id: string;
  rating: number;
}

export interface InterventionCompleteResponse {
  delta: { valence: number; arousal: number };
  effective: { valence: number; arousal: number };
  reward: number;
  helped: boolean;
  simulated: boolean;
}

export interface HistoryEventItem {
  event_id: string;
  session_id: string;
  ts: string;
  kind: CheckinKind | string;
  intervention_id?: string | null;
  fused: FusedOutput;
  weights: Record<string, number>;
  self_report: { valence: number | null; arousal: number | null };
  safety_flag?: string | null;
  stub: boolean;
  crisis_fallback: boolean;
  text_stored?: string | null;
}

export interface HistoryResponse {
  events: HistoryEventItem[];
}

export interface StateDistributionBucket {
  count: number;
  fraction: number;
}

export interface StressTrendDay {
  date: string;
  total_count: number;
  stress_count: number;
  stress_rate: number;
  mean_valence?: number | null;
  mean_arousal?: number | null;
}

export interface TopClusterItem {
  style_cluster: number | string;
  count: number;
  mean_reward: number;
  mean_rating?: number | null;
}

export interface InsightInterventionItem {
  intervention_id: string;
  track_id: string;
  track_title: string;
  style_cluster: number | string;
  pre_event_id: string;
  post_event_id?: string | null;
  target: Record<string, unknown>;
  rating?: number | null;
  delta: { valence: number | null; arousal: number | null };
  effective: { valence: number | null; arousal: number | null };
  reward?: number | null;
  helped?: boolean | null;
  control: boolean;
  simulated: boolean;
  started_at: string;
  completed_at?: string | null;
}

export interface InsightsResponse {
  total_events: number;
  simulated_events_excluded: number;
  crisis_fallback_events_excluded: number;
  simulated_interventions_excluded: number;
  state_distribution: Record<string, StateDistributionBucket>;
  stress_trend_7d: StressTrendDay[];
  top_clusters: TopClusterItem[];
  interventions: InsightInterventionItem[];
}

export interface HealthResponse {
  status: string;
}
