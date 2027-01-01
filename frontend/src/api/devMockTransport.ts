import { BACKEND_LIMITS, FALLBACK_RESOURCES, GATE_LIMITS } from "../config/constants";
import type {
  AuthStartRequest,
  CheckinResponse,
  ConsentsPayload,
  ErrorResponse,
  HistoryEventItem,
  InsightInterventionItem,
  InsightsResponse,
  InterventionCompleteRequest,
  InterventionCreateRequest,
  RecommendedTrack,
  SettingsUpdateRequest,
} from "../types/api";

interface MockRequest {
  path: string;
  method: string;
  token: string | null;
  body: BodyInit | null;
  responseType: "json" | "text" | "blob";
}

interface MockResult<T> {
  status: number;
  data?: T;
  error?: ErrorResponse;
}

interface MockState {
  userId: string | null;
  token: string | null;
  region: string;
  gate: number;
  gateOverride: number | null;
  consents: ConsentsPayload | null;
  events: HistoryEventItem[];
  interventions: InsightInterventionItem[];
}

const CRISIS_PHRASES = [
  "kill myself",
  "end my life",
  "take my own life",
  "want to die",
  "commit suicide",
  "suicide",
  "self harm",
  "self-harm",
  "hurt myself",
  "cut myself",
  "no reason to live",
  "better off dead",
];

const SIMULATED_TRACKS: RecommendedTrack[] = [
  {
    track_id: "sim_trk_01",
    title: "SIMULATED — Still Water Drift",
    score: 0.86,
    base: 0.88,
    prior: 0.98,
    bpm: 74,
    style_cluster: 0,
    duration_s: 45,
    audio_url: "/v1/tracks/sim_trk_01/audio",
    valence: 0.45,
    arousal: -0.25,
    source: "SIMULATED",
  },
  {
    track_id: "sim_trk_02",
    title: "SIMULATED — Lavender Horizon",
    score: 0.81,
    base: 0.84,
    prior: 0.96,
    bpm: 82,
    style_cluster: 2,
    duration_s: 45,
    audio_url: "/v1/tracks/sim_trk_02/audio",
    valence: 0.55,
    arousal: 0.05,
    source: "SIMULATED",
  },
  {
    track_id: "sim_trk_03",
    title: "SIMULATED — Quiet Focus Pulse",
    score: 0.77,
    base: 0.8,
    prior: 0.96,
    bpm: 104,
    style_cluster: 4,
    duration_s: 45,
    audio_url: "/v1/tracks/sim_trk_03/audio",
    valence: 0.38,
    arousal: 0.32,
    source: "SIMULATED",
  },
];

let mockSeq = 1;
function nextId(prefix: string): string {
  mockSeq += 1;
  return `${prefix}_sim_${String(mockSeq).padStart(4, "0")}`;
}

const state: MockState = {
  userId: null,
  token: null,
  region: "GLOBAL",
  gate: GATE_LIMITS.default,
  gateOverride: null,
  consents: null,
  events: [],
  interventions: [],
};

function err<T>(status: number, code: string, message: string): MockResult<T> {
  return { status, error: { error: { code, message } } };
}

function parseJsonBody<T>(body: BodyInit | null): T {
  if (typeof body !== "string") {
    throw new Error("Expected JSON string body");
  }
  return JSON.parse(body) as T;
}

function hasCrisisLanguage(text: string | null): boolean {
  if (!text) return false;
  const norm = text.toLowerCase().replace(/[^\w\s-]+/g, " ").replace(/\s+/g, " ");
  return CRISIS_PHRASES.some((phrase) => norm.includes(phrase));
}

function computeTarget(
  stateName: string,
  v: number,
  a: number,
): { mode: string; state: string; valence: number; arousal: number } {
  const centroids: Record<string, [number, number]> = {
    stress: [-0.4, 0.5],
    calm: [0.5, 0.0],
    focus: [0.4, 0.5],
    fatigue: [-0.2, -0.5],
  };
  if (stateName === "stress") {
    const [cv, ca] = centroids.calm;
    return { mode: "regulate", state: "calm", valence: (v + cv) / 2, arousal: (a + ca) / 2 };
  }
  if (stateName === "fatigue") {
    const [cv, ca] = centroids.focus;
    return { mode: "regulate", state: "focus", valence: (v + cv) / 2, arousal: (a + ca) / 2 };
  }
  if (stateName === "calm" || stateName === "focus") {
    return { mode: "maintain", state: stateName, valence: v, arousal: a };
  }
  const [cv, ca] = centroids.calm;
  return { mode: "regulate", state: "calm", valence: (v + cv) / 2, arousal: (a + ca) / 2 };
}

export function resetDevMockState(): void {
  state.userId = null;
  state.token = null;
  state.region = "GLOBAL";
  state.gate = GATE_LIMITS.default;
  state.gateOverride = null;
  state.consents = null;
  state.events = [];
  state.interventions = [];
}

export async function handleDevMockRequest<T>(req: MockRequest): Promise<MockResult<T>> {
  if (!import.meta.env.DEV) {
    return err(500, "mock_disabled", "Mock API is disabled in production builds");
  }

  const url = new URL(req.path, "http://localhost");
  const pathname = url.pathname;
  const method = req.method.toUpperCase();

  if (pathname === "/health" && method === "GET") {
    return { status: 200, data: { status: "ok" } as T };
  }

  if (pathname === "/v1/auth/start" && method === "POST") {
    const body = parseJsonBody<AuthStartRequest>(req.body);
    if (!body.age_confirmed_18_plus) {
      return err(400, "age_confirmation_required", "Users must confirm they are 18 years or older");
    }
    state.userId = nextId("usr");
    state.token = `mock-jwt-${state.userId}`;
    state.consents = { ...body.consents };
    state.region = "GLOBAL";
    state.gate = GATE_LIMITS.default;
    state.gateOverride = null;
    state.events = [];
    state.interventions = [];
    return { status: 200, data: { user_id: state.userId, token: state.token } as T };
  }

  // All remaining routes require Bearer token
  if (!req.token || (state.token && req.token !== state.token)) {
    return err(401, "unauthorized", "Invalid or missing Bearer token");
  }
  if (!state.token) {
    // Allow sessionStorage-restored dev mock token across page reloads
    state.token = req.token;
    state.userId = req.token.replace(/^mock-jwt-/, "") || "usr_sim_restored";
    if (!state.consents) {
      state.consents = {
        camera: true,
        microphone: true,
        text: true,
        behavior: false,
        store_text: false,
        research_use: false,
      };
    }
  }

  if (pathname === "/v1/me/consents" && method === "PUT") {
    const body = parseJsonBody<ConsentsPayload>(req.body);
    state.consents = { ...body };
    return { status: 200, data: { ...state.consents } as T };
  }

  if (pathname === "/v1/me/settings" && method === "PUT") {
    const body = parseJsonBody<SettingsUpdateRequest>(req.body);
    if (
      body.gate_override !== undefined &&
      body.gate_override !== null &&
      (body.gate_override < GATE_LIMITS.min || body.gate_override > GATE_LIMITS.max)
    ) {
      return err(422, "invalid_gate", `gate_override must be between ${GATE_LIMITS.min} and ${GATE_LIMITS.max}`);
    }
    if (body.region) state.region = body.region.toUpperCase();
    if ("gate_override" in body) {
      state.gateOverride = body.gate_override ?? null;
      state.gate = body.gate_override ?? GATE_LIMITS.default;
    }
    return { status: 200, data: { region: state.region, gate: state.gate } as T };
  }

  if (pathname === "/v1/me" && method === "DELETE") {
    resetDevMockState();
    return { status: 204 };
  }

  if (pathname === "/v1/checkin" && method === "POST") {
    if (!(req.body instanceof FormData)) {
      return err(422, "validation_error", "Check-in requires multipart/form-data");
    }
    const kind = String(req.body.get("kind") || "standalone");
    const sessionId = String(req.body.get("session_id") || nextId("ses"));
    const interventionId = req.body.get("intervention_id") ? String(req.body.get("intervention_id")) : null;
    const frames = req.body.getAll("frames").filter((f): f is File => f instanceof File && f.size > 0);
    const audio = req.body.get("audio");
    const hasAudio = audio instanceof File && audio.size > 0;
    const rawText = req.body.get("text");
    const textVal = typeof rawText === "string" && rawText.trim() ? rawText.trim() : null;
    const rawSelfReport = req.body.get("self_report");

    if (frames.length > BACKEND_LIMITS.maxFrames) {
      return err(413, "payload_too_large", `At most ${BACKEND_LIMITS.maxFrames} frames are allowed`);
    }
    for (const frame of frames) {
      if (frame.size > BACKEND_LIMITS.maxFrameBytes) {
        return err(413, "payload_too_large", "Frame exceeds 200 KB limit");
      }
    }
    if (hasAudio && audio.size > BACKEND_LIMITS.maxAudioBytes) {
      return err(413, "payload_too_large", "Audio payload exceeds 200 KB limit");
    }
    if (textVal && textVal.length > BACKEND_LIMITS.maxTextChars) {
      return err(413, "payload_too_large", "Text exceeds 2000 character limit");
    }

    if (frames.length === 0 && !hasAudio && !textVal) {
      return err(422, "no_modalities", "At least one modality (frames, audio, or text) is required");
    }

    const consents = state.consents!;
    const active: string[] = [];
    if (frames.length > 0 && consents.camera) active.push("face");
    if (hasAudio && consents.microphone) active.push("speech");
    if (textVal && consents.text) active.push("text");

    if (active.length === 0) {
      return err(403, "consent_missing", "Consent is required for at least one submitted modality");
    }

    const crisis = active.includes("text") && hasCrisisLanguage(textVal);
    const persistent = !crisis && Boolean(textVal && textVal.toLowerCase().includes("persistent_negative_test"));

    let valence = kind === "post" ? 0.32 : -0.34;
    let arousal = kind === "post" ? 0.08 : 0.44;
    let detectedState = kind === "post" ? "calm" : "stress";
    if (textVal && textVal.toLowerCase().includes("tired")) {
      valence = -0.18;
      arousal = -0.38;
      detectedState = "fatigue";
    }
    if (crisis) {
      valence = 0.0;
      arousal = 0.0;
      detectedState = "ambiguous";
    }

    const weights: Record<string, number> = {};
    active.forEach((m) => {
      weights[m] = Number((1 / active.length).toFixed(4));
    });

    const baseProbs = {
      neutral: 0.14,
      happy: kind === "post" ? 0.36 : 0.06,
      sad: 0.12,
      angry: kind === "post" ? 0.04 : 0.38,
      fear: 0.12,
      disgust: 0.04,
      surprise: 0.04,
      calm: kind === "post" ? 0.14 : 0.1,
    };

    const modalities: CheckinResponse["modalities"] = {
      face: active.includes("face")
        ? { probs: baseProbs, confidence: 0.71, va: [valence, arousal], stub: true }
        : null,
      speech: active.includes("speech")
        ? { probs: baseProbs, confidence: 0.68, stub: true }
        : null,
      text: active.includes("text")
        ? { probs: baseProbs, confidence: 0.74, stub: true }
        : null,
    };

    const skipped = (["face", "speech", "text"] as const).filter((m) => !active.includes(m));
    const eventId = nextId("evt");
    const target = computeTarget(detectedState, valence, arousal);
    const resources = crisis || persistent
      ? FALLBACK_RESOURCES[state.region] || FALLBACK_RESOURCES.GLOBAL
      : null;

    let selfReportParsed = { valence: null as number | null, arousal: null as number | null };
    if (typeof rawSelfReport === "string" && rawSelfReport.trim()) {
      const parsed = JSON.parse(rawSelfReport) as { valence: number; arousal: number };
      selfReportParsed = { valence: parsed.valence, arousal: parsed.arousal };
    }

    const safetyFlag = crisis ? "crisis_language" : persistent ? "persistent_negative" : null;
    const fused = {
      valence,
      arousal,
      state: detectedState,
      state_confidence: crisis ? 0 : 0.71,
      ambiguous: detectedState === "ambiguous",
    };

    state.events.push({
      event_id: eventId,
      session_id: sessionId,
      ts: new Date().toISOString(),
      kind,
      intervention_id: interventionId,
      fused,
      weights,
      self_report: selfReportParsed,
      safety_flag: safetyFlag,
      stub: true,
      crisis_fallback: crisis,
      text_stored: consents.store_text && !crisis ? textVal : null,
    });

    const resp: CheckinResponse = {
      event_id: eventId,
      modalities,
      skipped: [...skipped],
      weights,
      fused,
      target,
      safety: { flag: safetyFlag, show_support: Boolean(safetyFlag) },
      resources,
      stub: true,
    };
    return { status: 200, data: resp as T };
  }

  if (pathname === "/v1/recommendations" && method === "GET") {
    const eventId = url.searchParams.get("event_id") || "";
    const evt = state.events.find((e) => e.event_id === eventId);
    if (!evt) {
      return err(404, "event_not_found", "Emotion event not found");
    }
    if (evt.safety_flag === "crisis_language" || evt.crisis_fallback) {
      return err(403, "safety_override", "Music recommendations are disabled when crisis language is detected");
    }
    return { status: 200, data: { tracks: SIMULATED_TRACKS } as T };
  }

  if (pathname === "/v1/interventions" && method === "POST") {
    const body = parseJsonBody<InterventionCreateRequest>(req.body);
    const evt = state.events.find((e) => e.event_id === body.pre_event_id);
    if (!evt) return err(404, "event_not_found", "Pre check-in event not found");
    if (evt.safety_flag === "crisis_language") {
      return err(403, "safety_override", "Interventions are disabled when crisis language is detected");
    }
    const track = SIMULATED_TRACKS.find((t) => t.track_id === body.track_id);
    if (!track) return err(404, "track_not_found", "Track not found");

    const interventionId = nextId("int");
    state.interventions.push({
      intervention_id: interventionId,
      track_id: track.track_id,
      track_title: track.title,
      style_cluster: track.style_cluster,
      pre_event_id: body.pre_event_id,
      post_event_id: null,
      target: body.target as unknown as Record<string, unknown>,
      rating: null,
      delta: { valence: null, arousal: null },
      effective: { valence: null, arousal: null },
      reward: null,
      helped: null,
      control: Boolean(body.control),
      simulated: true,
      started_at: new Date().toISOString(),
      completed_at: null,
    });
    return { status: 200, data: { intervention_id: interventionId } as T };
  }

  const completeMatch = pathname.match(/^\/v1\/interventions\/([^/]+)\/complete$/);
  if (completeMatch && method === "POST") {
    const intId = decodeURIComponent(completeMatch[1]);
    const body = parseJsonBody<InterventionCompleteRequest>(req.body);
    const item = state.interventions.find((i) => i.intervention_id === intId);
    if (!item) return err(404, "intervention_not_found", "Intervention not found");
    if (item.completed_at) return err(409, "intervention_already_completed", "Intervention already completed");

    const pre = state.events.find((e) => e.event_id === item.pre_event_id);
    const post = state.events.find((e) => e.event_id === body.post_event_id);
    if (!pre || !post) return err(404, "event_not_found", "Pre or post event not found");
    if (post.safety_flag === "crisis_language") {
      return err(403, "safety_override", "Reward optimization is disabled when crisis language is detected");
    }

    const dv = Number((post.fused.valence - pre.fused.valence).toFixed(4));
    const da = Number((post.fused.arousal - pre.fused.arousal).toFixed(4));
    const tv = Number((item.target.valence as number) ?? 0.1);
    const ta = Number((item.target.arousal as number) ?? 0.2);
    const ev = Number(((Math.abs(tv - pre.fused.valence) - Math.abs(tv - post.fused.valence)) / 2).toFixed(4));
    const ea = Number(((Math.abs(ta - pre.fused.arousal) - Math.abs(ta - post.fused.arousal)) / 2).toFixed(4));
    const rExp = (body.rating - 1) / 4;
    const reward = Number((0.4 * rExp + 0.3 * ev + 0.3 * ea).toFixed(4));
    const helped = reward > 0;

    item.post_event_id = body.post_event_id;
    item.rating = body.rating;
    item.delta = { valence: dv, arousal: da };
    item.effective = { valence: ev, arousal: ea };
    item.reward = reward;
    item.helped = helped;
    item.completed_at = new Date().toISOString();

    return {
      status: 200,
      data: {
        delta: { valence: dv, arousal: da },
        effective: { valence: ev, arousal: ea },
        reward,
        helped,
        simulated: true,
      } as T,
    };
  }

  if (pathname.match(/^\/v1\/tracks\/[^/]+\/audio$/) && method === "GET") {
    return err(404, "audio_not_available", "Playable audio is not available for simulated or unbacked tracks");
  }

  if (pathname === "/v1/history" && method === "GET") {
    const limit = Number(url.searchParams.get("limit") || 100);
    return { status: 200, data: { events: state.events.slice(-limit) } as T };
  }

  if (pathname === "/v1/insights" && method === "GET") {
    const emptyDist = {
      stress: { count: 0, fraction: 0 },
      calm: { count: 0, fraction: 0 },
      focus: { count: 0, fraction: 0 },
      fatigue: { count: 0, fraction: 0 },
      ambiguous: { count: 0, fraction: 0 },
    };
    const today = new Date();
    const trend = Array.from({ length: 7 }, (_, i) => {
      const d = new Date(today);
      d.setUTCDate(today.getUTCDate() - (6 - i));
      return {
        date: d.toISOString().slice(0, 10),
        total_count: 0,
        stress_count: 0,
        stress_rate: 0,
        mean_valence: null,
        mean_arousal: null,
      };
    });
    const insights: InsightsResponse = {
      total_events: 0,
      simulated_events_excluded: state.events.filter((e) => e.stub).length,
      crisis_fallback_events_excluded: state.events.filter((e) => e.crisis_fallback).length,
      simulated_interventions_excluded: state.interventions.length,
      state_distribution: emptyDist,
      stress_trend_7d: trend,
      top_clusters: [],
      interventions: [],
    };
    return { status: 200, data: insights as T };
  }

  if (pathname === "/v1/export" && method === "GET") {
    if (!state.consents?.research_use) {
      return err(403, "consent_missing", "Research-use consent is required to export data");
    }
    const header =
      "event_seq,ts_hour_utc,kind,state,valence,arousal,state_confidence,ambiguous,self_report_valence,self_report_arousal,safety_flag,modalities_active,linked_intervention_seq,track_style_cluster,control,rating,delta_valence,delta_arousal,effective_valence,effective_arousal,reward,helped\n";
    return { status: 200, data: header as T };
  }

  return err(404, "not_found", `No mock handler for ${method} ${pathname}`);
}
