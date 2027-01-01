# AURA Part 7 Implementation Plan: Frontend

## Goal Description

Build the web frontend for **AURA** (Adaptive Unified Responsive Affective Therapeutic Ecosystem) in `frontend/` using **React + Vite + TypeScript + Recharts**, implementing every screen and user flow in [AURA_PRD_TRD.md](file:///E:/aura/docs/AURA_PRD_TRD.md) (PRD §6–10, TRD §13 & §16) against the existing Part 0–6 FastAPI backend contracts while strictly enforcing privacy, non-clinical framing, safety overrides, and clear separation of `SIMULATED` outputs.

No backend source files, existing backend tests (93 passing), or documented deployment blockers in [PROGRESS.md](file:///E:/aura/docs/PROGRESS.md) will be altered unless you explicitly approve an optional CORS addition.

---

## User Review Required

> [!IMPORTANT]
> **Framework Conflict Check (Requirement 1):**
> Neither [AURA_PRD_TRD.md](file:///E:/aura/docs/AURA_PRD_TRD.md) nor [MASTER_PROMPT.md](file:///E:/aura/docs/MASTER_PROMPT.md) specifies **React Native** — PRD §3.2 explicitly states *"Native mobile builds. Web is the target."*
>
> The only framework discrepancy between the two docs is:
> - **TRD §2 (`AURA_PRD_TRD.md`)** lists `Flutter (web first) + fl_chart`, with the explicit `[Decision]` fallback: *"If neither of you knows Flutter, use React + Vite + Recharts instead. The API contract is identical, so this does not affect the rest."*
> - **`MASTER_PROMPT.md` (§1 & Part 7)** sets the default to **React + Vite + TypeScript + Recharts** (*"Tell me if you want to change it before Part 7"*).
>
> **Proposed decision:** Proceed with **React + Vite + TypeScript + Recharts** per `MASTER_PROMPT.md`. Please confirm before implementation begins.

> [!NOTE]
> **Decisions Requiring Your Approval:**
> 1. **Tech stack:** Confirm **React + Vite + TypeScript + Recharts + CSS Modules** (over Flutter Web) and lightweight client-side routing (`react-router-dom`) + icons (`lucide-react`).
> 2. **Backend CORS vs. Vite Proxy:** `backend/app/main.py` currently has no `CORSMiddleware`. Using Vite's built-in dev proxy (`/v1` and `/health` → `http://127.0.0.1:8000`) keeps dev requests same-origin without touching `backend/` or risking Part 0–6 stability. Should we rely on the Vite proxy in Part 7 and defer Docker/nginx or CORS headers to Part 8?
> 3. **Session Persistence Without `GET /v1/me`:** The backend (`backend/app/api/me.py`) exposes `PUT /v1/me/consents`, `PUT /v1/me/settings`, and `DELETE /v1/me`, but has **no `GET /v1/me` endpoint**. On page reload, the frontend must either re-onboard or persist non-sensitive session state (`user_id`, `token`, `consents`, `region`, `gate`, `gate_override`) in `localStorage` and validate the JWT via `GET /v1/history?limit=1` (clearing storage on `401`). Confirm storing those non-media session fields in `localStorage` (and wiping them on `DELETE /v1/me`).
> 4. **Simulated Track Playback UX:** `GET /v1/tracks/{track_id}/audio` returns `404 audio_not_available` for `source === "SIMULATED"`. Confirm our plan to never render a fake audio player for simulated tracks, and instead display a **`SIMULATED TRACK — Audio Unavailable`** card with an optional 45 s reflection/4-4-4-4 box-breathing timer and a button to proceed to Post Check-in + Rating.

---

## 1. Recommended Frontend Technology Stack & Justification

| Layer | Choice | Justification |
|---|---|---|
| UI Framework | **React 18 + TypeScript 5** | Matches `MASTER_PROMPT.md` §1 & Part 7; strict static typing prevents drift from backend Pydantic schemas (`CheckinResponse`, `InsightsResponse`, etc.). |
| Build Tool | **Vite 6** | Sub-second HMR, minimal memory footprint on 7.75 GB RAM laptop, native `/v1` proxy for local FastAPI, tree-shakes dev mock API out of production bundles. |
| Routing | **React Router v6 (`react-router-dom`)** | Declarative route guards for onboarding/consent, active intervention continuity, and immediate crisis-support redirect. |
| Charts | **Recharts** + **Custom SVG Circumplex Plot** | Recharts is explicitly specified in `MASTER_PROMPT.md` for timeline and distribution charts; a bespoke accessible SVG circumplex scatter plot gives exact control over the 4 TRD §8.2 state threshold regions (`stress`, `calm`, `focus`, `fatigue`, ambiguous zone) and pre→target→post arrows. |
| Styling | **CSS Modules + CSS Variables** | Zero runtime overhead, zero extra PostCSS/Tailwind dependency bloat, clean responsive grid/flexbox, crisp WCAG AA focus states and CSS-driven 4-4-4-4 breathing animations. |
| Icons | **`lucide-react`** | Tiny tree-shakeable SVG icons so emotional states and alerts are never conveyed by color alone (PRD §9 Accessibility). |
| Media Capture | **Browser `MediaDevices.getUserMedia`, HTML5 `<canvas>`, Web Audio API** | Zero external media libraries; encodes ≤224×224 JPEG frames (`quality: 0.8`) and 16 kHz mono 16-bit PCM WAV (~96 KB for 3 s, well under 200 KB) completely in memory. |
| Testing | **Vitest + React Testing Library + `jsdom` + `@testing-library/user-event`** | Lightweight, fast unit/component/integration tests runnable on CPU with minimal RAM; browser E2E verified via built-in browser tool against dev mock / local API. |

---

## 2. Proposed Folder Structure

All Part 7 deliverables live inside `frontend/`:

```text
frontend/
├── index.html
├── package.json
├── package-lock.json
├── tsconfig.json
├── tsconfig.app.json
├── tsconfig.node.json
├── vite.config.ts                       # Vite config + /v1 & /health proxy + Vitest config
├── .env.example                         # VITE_API_BASE_URL, VITE_USE_MOCK_API (dev only)
└── src/
    ├── main.tsx
    ├── App.tsx                          # Router, Auth/Consent guards, Crisis global guard
    ├── styles/
    │   ├── tokens.css                   # Palette, typography, spacing, radii, z-index
    │   ├── global.css                   # Base reset, focus rings, sr-only, responsive shell
    │   └── states.css                   # State badge & non-color pattern tokens
    ├── types/
    │   └── api.ts                       # Exact TypeScript mirrors of backend Pydantic schemas
    ├── config/
    │   └── constants.ts                 # Mirrors config.yaml bounds (max 6 frames, 200KB, 2000 chars, regions, state thresholds)
    ├── api/
    │   ├── client.ts                    # Typed fetch wrapper, Bearer JWT injection, structured AppError parsing
    │   ├── endpoints.ts                 # Typed wrappers for the 12 /v1/* endpoints + /health
    │   └── devMockTransport.ts          # DEV-ONLY (import.meta.env.DEV) simulated API layer; clearly labeled SIMULATED
    ├── state/
    │   ├── SessionContext.tsx           # user_id, token, consents, region, gate, logout/delete cleanup
    │   └── InterventionContext.tsx      # In-memory active preEvent, recommendations, activeIntervention, postSummary
    ├── media/
    │   ├── useCameraCapture.ts          # Consent-gated webcam stream, 224x224 JPEG encoder (<=200 KB), strict track teardown
    │   ├── useAudioCapture.ts           # Consent-gated mic stream, Web Audio level meter, 16 kHz mono WAV encoder (<=200 KB)
    │   └── wavEncoder.ts                # Pure in-memory Float32 -> 16 kHz mono 16-bit PCM WAV encoder
    ├── components/
    │   ├── layout/
    │   │   ├── AppShell.tsx             # Responsive nav, non-clinical footer, dev-mock/stub banner, active safety banner
    │   │   └── ProtectedRoute.tsx       # Redirects unauthenticated users to /welcome
    │   ├── safety/
    │   │   ├── CrisisSupportPanel.tsx   # Immediate crisis notice, global/regional helplines, blocks music
    │   │   └── PersistentNegativeBanner.tsx # Non-diagnostic supportive prompt with dismiss
    │   ├── charts/
    │   │   ├── CircumplexPlot.tsx       # SVG V-A plane with shaded TRD §8.2 regions, pre/target/post points & arrows
    │   │   ├── ConfidenceBars.tsx       # Per-modality weights, calibrated confidence, skipped badges
    │   │   └── DashboardCharts.tsx      # Recharts V-A / stress 7-day timeline & state distribution
    │   ├── checkin/
    │   │   ├── CameraCaptureCard.tsx    # Live preview, REC badge, frame count (1–6), permission-denied fallback
    │   │   ├── AudioCaptureCard.tsx     # Live level meter, 3 s countdown, REC badge, permission-denied fallback
    │   │   ├── TextInputCard.tsx        # 2,000-char textarea + counter + store_text privacy indicator
    │   │   └── SelfReportSlider.tsx     # Optional 2D/paired Valence & Arousal manual slider (never fused)
    │   ├── intervention/
    │   │   ├── TrackListCard.tsx        # Ranked tracks, score/base/prior, BPM, SIMULATED badge
    │   │   ├── AudioPlayerCard.tsx      # Real <audio> player OR honest SIMULATED unavailable-audio timer card
    │   │   └── BoxBreathingTimer.tsx    # 4-4-4-4 animated breathing guide (FR-13)
    │   └── common/
    │       ├── StateBadge.tsx           # Icon + text + border style + accessible label (never color alone)
    │       ├── SimulatedBanner.tsx      # Explicit warning whenever stub=true or source=SIMULATED
    │       ├── ErrorBanner.tsx          # Maps backend error codes to user-friendly messages + retry
    │       └── ConfirmDialog.tsx        # Accessible modal for Delete My Data & consent changes
    ├── screens/
    │   ├── WelcomeScreen.tsx            # Screen 1: Welcome, non-clinical framing, 18+ gate
    │   ├── ConsentScreen.tsx            # Screen 2: Per-sensor & data-use toggles -> POST /v1/auth/start
    │   ├── HomeScreen.tsx               # Screen 3: Big Check-in CTA, last state, streak, quick actions
    │   ├── CheckinScreen.tsx            # Screen 4: Multimodal capture (standalone or pre)
    │   ├── ResultScreen.tsx             # Screen 5: State, CircumplexPlot, ConfidenceBars, Target, CTAs
    │   ├── PlayerScreen.tsx             # Screen 6: Track selection, playback / SIMULATED timer, breathing prompt
    │   ├── PostCheckinScreen.tsx        # Screen 7: Post check-in capture (kind="post") + 1–5 star rating
    │   ├── SummaryScreen.tsx            # Screen 8: Before/after CircumplexPlot, raw Δ + effective shift, reward
    │   ├── DashboardScreen.tsx          # Screen 9: Timeline, distribution, What Helps You, intervention/event history
    │   ├── SettingsScreen.tsx           # Screen 10: Consent toggles, region, gate override, CSV export, delete data
    │   └── SupportScreen.tsx            # Screen 11: Non-clinical crisis & support resources
    └── test/
        ├── setup.ts                     # @testing-library/jest-dom + MediaDevices/AudioContext test shims
        ├── onboarding.test.tsx
        ├── checkinAndConsent.test.tsx
        ├── safetyOverride.test.tsx
        ├── interventionFlow.test.tsx
        ├── dashboardAndSettings.test.tsx
        └── wavEncoder.test.ts
```

---

## 3. Complete Screen Inventory (PRD §8)

Every screen explicitly handles **loading**, **empty**, **error**, **permission-denied**, **unavailable-model (`503`)**, and **`SIMULATED`/`stub`** states.

| # | Screen & Route | Purpose & Required UI Elements | Edge, Error & Privacy States |
|---|---|---|---|
| 1 | **Welcome & Age Check** (`/welcome`) | Product introduction, explicit *"not a medical device / gives no diagnosis"* disclaimer, bias note, **18+ confirmation checkbox**, primary CTA to Consent. | Disabled Continue button until 18+ checked; if returning user has valid token, redirects to `/`. |
| 2 | **Consent** (`/consent`) | Independent toggles for `camera`, `microphone`, `text`, `behavior` (shown disabled with *"Stretch — inactive in MVP"* badge), `store_text` (off by default), `research_use` (off by default). Clear table of what is stored vs. never stored. Calls `POST /v1/auth/start`. | Blocks submission if all capture sensors (`camera`, `microphone`, `text`) are off (or warns user at least one is needed to check in); handles `400 age_confirmation_required` and network offline errors without losing toggle selections. |
| 3 | **Home** (`/`) | Prominent **Check in** button, Last State card (`StateBadge`, V-A summary, timestamp), **Streak** counter (consecutive days with check-ins computed from `GET /v1/history`), persistent-negative banner if active, quick links to Dashboard, Settings, Support. | Empty state for new users (*"No check-ins yet — start your first 3-second check-in"*); loading skeleton; graceful `GET /v1/history` error retry; clearly marks if last check-in was `stub: true`. |
| 4 | **Check-in Capture** (`/checkin`) | Renders **only** consented modalities: Camera preview (`224×224` capture, up to 6 JPEG frames) with visible `REC` dot; Microphone live level bar + 3 s timer with `REC` dot; Text box (`≤ 2,000` chars + counter + `store_text` notice); Optional Self-Report V-A slider (`valence`, `arousal` in `[-1, 1]`, off until enabled). Single **Capture & Analyze** button runs a synchronized 3–5 s window or text-only submit. | Permission-denied / hardware-missing fallback cards per sensor (e.g. *"Camera permission denied — continue with mic or text"*); immediately stops all `MediaStreamTrack`s on finish, cancel, unmount, or consent revocation; blocks submit if 0 modalities have usable input (`no_modalities`); handles `403 consent_missing`, `413 payload_too_large`, `422 no_modalities`, `503 model_unavailable`. |
| 5 | **Result** (`/result`) | `StateBadge` (or *"Unclear / Ambiguous"* explanation), `CircumplexPlot` showing V-A point & target point, `ConfidenceBars` (per-modality weights, confidence, `skipped` list), Target panel (`regulate`→`calm`/`focus` or `maintain`), optional `SimulatedBanner` (`stub === true`). CTAs: **"Play music for me"**, **"Box Breathing (4-4-4-4)"**, **"Done / Back Home"**. | If `safety.flag === "crisis_language"`, immediately hides music CTA and routes to `/support` (Crisis Override). If `safety.flag === "persistent_negative"`, renders `PersistentNegativeBanner`. If no active check-in in memory, falls back cleanly or redirects Home. |
| 6 | **Player & Breathing** (`/player`) | Fetches `GET /v1/recommendations?event_id=...&n=5`. Lists ranked tracks (title, score, BPM, cluster, duration, `SIMULATED` badge when `source === "SIMULATED"`). Picking a track calls `POST /v1/interventions` (`control: false`). Includes toggleable **4-4-4-4 Box Breathing** timer (`BoxBreathingTimer`) and **"Finish & Re-check"** / **"Skip"** button. | **Audio unavailability:** If `track.source === "SIMULATED"`, never mounts a playable `<audio>` pointing to a 404 endpoint; shows *"SIMULATED TRACK — Playable audio is unavailable"* with a 45 s silent/breathing reflection timer. For real tracks, handles `<audio>` network/404 errors gracefully without crashing. Blocks if `403 safety_override`. |
| 7 | **Post-Check-in & Rating** (`/post-checkin`) | Reuses the consent-gated capture UI with `kind: "post"` and `intervention_id`. Adds a required **1–5 Star Rating** control (`1 = Not helpful` … `5 = Very helpful`). Submitting runs `POST /v1/checkin` (`kind="post"`) then `POST /v1/interventions/{id}/complete`. | If `POST /v1/checkin` detects `crisis_language`, **aborts** `complete` (backend also blocks with `403 safety_override`) and redirects immediately to `/support`. Handles `409 intervention_already_completed` and `422 no_modalities`. |
| 8 | **Intervention Summary** (`/summary`) | `CircumplexPlot` showing **Before (Pre)** → **Target** → **After (Post)** arrow. Displays raw signed shift (`ΔV`, `ΔA`), effective shift toward target (`ΔV_eff`, `ΔA_eff`), reward score, and plain-language feedback (*"This helped"* vs *"Didn't help this time — AURA updated your preferences"*). Flags `simulated: true` if applicable. | Guarded against direct navigation with no summary in state; CTAs to Home or Dashboard. |
| 9 | **Dashboard** (`/dashboard`) | Powered by `GET /v1/insights` + `GET /v1/history`: 7-day Valence/Arousal & Stress Rate timeline (`Recharts`), State Distribution chart (`Recharts`), **"What Helps You"** top style clusters (`mean_reward`, `mean_rating`), Intervention History table, and Filterable Check-in History (`from`/`to` date inputs). | Shows explicit banner reporting `simulated_events_excluded`, `crisis_fallback_events_excluded`, and `simulated_interventions_excluded` counts so users understand why simulated/crisis events are excluded from genuine analytics. Rich empty states when `total_events === 0`. |
| 10 | **Settings** (`/settings`) | Live sensor & privacy toggles (`PUT /v1/me/consents`), Region selector (`GLOBAL`, `IN`) + optional Confidence Gate Override (`Auto` vs `0.50–0.70`) via `PUT /v1/me/settings`, **Research CSV Export** (`GET /v1/export` download), **Delete All My Data** (`DELETE /v1/me` with `ConfirmDialog`), and link to Support screen. | Export button explains requirement if `research_use` is `false` (and handles `403 consent_missing`). Delete confirmation requires explicit action, clears `localStorage` + React state, stops any active streams, and routes to `/welcome`. |
| 11 | **Safety / Support** (`/support`) | Prominent non-clinical notice (*"AURA is not a medical service and is not a crisis service"*), Global directory (`https://findahelpline.com`), Regional resources (e.g., `Tele-MANAS 14416 (verify before release)` for `IN`), calming non-music grounding message, and **"Return Home"** button (only after acknowledging; never offers music playback for a crisis event). | Works both when triggered automatically by `crisis_language` (receiving `CheckinResponse.resources`) and when opened manually from Navigation/Settings (falling back to mirrored `config.yaml` resource list for the user's selected region). |

---

## 4. User Navigation Flow

```mermaid
flowchart TD
    Start(["App Load"]) --> CheckAuth{"Valid JWT in\nlocalStorage?"}
    CheckAuth -- "No / 401" --> Welcome["1. Welcome & 18+ Check"]
    Welcome --> Consent["2. Per-Sensor Consent\n(POST /v1/auth/start)"]
    Consent --> Home["3. Home\n(Last State, Streak)"]
    CheckAuth -- "Yes" --> Home

    Home --> Checkin["4. Check-in Capture\n(Cam / Mic / Text / Self-Report)"]
    Home --> Dashboard["9. Dashboard & History"]
    Home --> Settings["10. Settings & Data"]
    Home --> Support["11. Safety / Support"]

    Checkin -->|"POST /v1/checkin"| SafetyGate{"safety.flag ==\ncrisis_language?"}
    SafetyGate -- "Yes (Override)" --> Support
    SafetyGate -- "No" --> Result["5. Emotion Result\n(V-A Plot, Bars, Target)"]

    Result -- "Skip / Done" --> Home
    Result -- "Breathing Only" --> BreathingModal["Box Breathing 4-4-4-4"]
    Result -- "Play Music" --> Player["6. Music Player\n(GET /recommendations\nPOST /interventions)"]

    Player -- "Listen / Simulated Timer\n+ Optional Breathing" --> PostCheckin["7. Post-Check-in + Rating\n(POST /checkin kind=post)"]
    PostCheckin --> PostSafetyGate{"safety.flag ==\ncrisis_language?"}
    PostSafetyGate -- "Yes (Override)" --> Support
    PostSafetyGate -- "No" --> Complete["POST /interventions/{id}/complete"]
    Complete --> Summary["8. Intervention Summary\n(Before/After Plot & Reward)"]
    Summary --> Home

    Settings -- "DELETE /v1/me" --> Welcome
```

---

## 5. Design System and Visual Direction

- **Visual Tone:** Calm, grounded, human-centric editorial studio aesthetic — soft off-white canvas (`#F7F8F6`), warm slate cards (`#FFFFFF` with `#E2E7E3` hairline borders), deep forest-slate typography (`#182420` primary, `#52605A` secondary), and a muted teal primary accent (`#1E6B63`). Avoids clinical hospital blues/sterile grays and avoids neon gamification.
- **Typography:** System-first humanist sans-serif (`Inter`, `Segoe UI`, `system-ui`) paired with monospace tabular numbers (`tabular-nums`) for V-A coordinates, BPM, confidence scores, and countdown timers.
- **Accessibility & Non-Color Encoding (PRD §9):**
  - WCAG AA contrast (≥ 4.5:1 for body text, ≥ 3:1 for chart regions and focus rings).
  - Keyboard-navigable controls with visible `:focus-visible` outlines, ARIA live regions for recording status (`REC`), and `<label>` associations on all sliders/toggles.
  - **States never conveyed by color alone** — each state (`stress`, `calm`, `focus`, `fatigue`, `ambiguous`) pairs a distinct color token with a dedicated `lucide-react` icon, uppercase pill label, and plain-language description:
    - `stress`: Amber-coral (`#B45309`) + `Zap` / `AlertCircle`
    - `calm`: Sage-teal (`#0F766E`) + `Wind` / `Smile`
    - `focus`: Indigo-slate (`#3730A3`) + `Compass` / `Target`
    - `fatigue`: Muted plum-slate (`#6B5B7B`) + `Moon` / `BatteryLow`
    - `ambiguous`: Neutral stone (`#4B5563`) + `HelpCircle`
- **Custom Circumplex SVG (`CircumplexPlot.tsx`):**
  - Plots Valence (`x: -1..+1`) vs. Arousal (`y: -1..+1`) with shaded geometric regions matching `backend/config.yaml` thresholds (`stress: V < -0.1, A > 0.2`; `calm: V > 0.1, -0.2 <= A <= 0.2`; `focus: V > 0.1, A > 0.2`; `fatigue: A < -0.2`).
  - Plots current point, target point, and (on Summary) before→after dashed vector arrow.
- **Non-Clinical Copy Rule (PRD §10.5 & AGENT_RULES #14):**
  - Copy consistently reads *"approximate affective state used for music selection"*.
  - Strictly prohibits words like *"diagnosis"*, *"diagnosed"*, *"depression"*, *"anxiety disorder"*, or *"treatment"*.
- **Responsive Layout:** Mobile-first single-column (`< 768px`) to clean 2-column desktop workspace (`max-width: 1120px`), with persistent top bar on desktop and clean compact navigation on narrow viewports.

---

## 6. API-to-Screen Mapping (Actual Backend Contracts)

All paths are prefixed with `/v1` (except `/health`). Error responses follow `{"error": {"code": string, "message": string}}`.

| Endpoint | Used By Screen(s) | Request Shape | Response Fields Used | Error Handling |
|---|---|---|---|---|
| `GET /health` | `AppShell` (connectivity indicator) | None | `{"status": "ok"}` | Shows offline/unreachable banner without dropping local form state |
| `POST /v1/auth/start` | `ConsentScreen` | `{age_confirmed_18_plus: boolean, consents: ConsentsPayload}` | `{user_id, token}` | `400 age_confirmation_required`, `422 validation_error` |
| `PUT /v1/me/consents` | `SettingsScreen` | `ConsentsPayload` (`camera`, `microphone`, `text`, `behavior`, `store_text`, `research_use`) | `ConsentsPayload` | `401 unauthorized`, `404 not_found` |
| `PUT /v1/me/settings` | `SettingsScreen` | `{region?: string \| null, gate_override?: number \| null}` | `{region, gate}` | `422 invalid_gate` (outside `0.5–0.7`), `401`, `404` |
| `DELETE /v1/me` | `SettingsScreen` | None | `204 No Content` | `401 unauthorized` → still clears local session |
| `POST /v1/checkin` | `CheckinScreen`, `PostCheckinScreen` | `multipart/form-data`: `kind` (`"pre"\|"post"\|"standalone"`), optional `session_id`, `intervention_id`, `frames` (0–6 JPEG ≤200 KB), `audio` (0–1 WAV ≤200 KB), `text` (≤2000 chars), `self_report` (JSON `{valence, arousal}`) | `event_id`, `modalities.{face,speech,text}`, `skipped`, `weights`, `fused.{valence,arousal,state,state_confidence,ambiguous}`, `target.{mode,state,valence,arousal}`, `safety.{flag,show_support}`, `resources`, `stub` | `403 consent_missing`, `413 payload_too_large`, `422 no_modalities` / `invalid_self_report`, `404`/`409` on invalid `intervention_id`, `503 model_unavailable` |
| `GET /v1/recommendations` | `PlayerScreen` | Query: `event_id`, optional `n` | `tracks[]`: `track_id`, `title`, `score`, `base`, `prior`, `bpm`, `style_cluster`, `duration_s`, `audio_url`, `valence`, `arousal`, `source` | `403 safety_override` (routes to `/support`), `404 event_not_found` |
| `POST /v1/interventions` | `PlayerScreen` | `{pre_event_id, track_id, target, control}` | `{intervention_id}` | `403 safety_override`, `404 event_not_found` / `track_not_found`, `422 invalid_event_kind` |
| `POST /v1/interventions/{id}/complete` | `PostCheckinScreen` → `SummaryScreen` | `{post_event_id, rating}` (`1..5`) | `{delta, effective, reward, helped, simulated}` | `403 safety_override`, `409 intervention_already_completed` / `event_already_used`, `422 invalid_post_event` / `invalid_event_order` |
| `GET /v1/tracks/{track_id}/audio` | `AudioPlayerCard` (only when `source !== "SIMULATED"`) | Path param `track_id` | `audio/mpeg` stream | `404 audio_not_available` / `track_not_found` → fallback to non-audio completion notice |
| `GET /v1/history` | `HomeScreen`, `DashboardScreen`, `App` (session check) | Query: optional `from`, `to` (ISO-8601), `limit` | `events[]`: `event_id`, `session_id`, `ts`, `kind`, `intervention_id`, `fused`, `weights`, `self_report`, `safety_flag`, `stub`, `crisis_fallback`, `text_stored` | `401` (clears expired/deleted session), `422 invalid_date_range` |
| `GET /v1/insights` | `DashboardScreen` | None | `total_events`, `simulated_events_excluded`, `crisis_fallback_events_excluded`, `simulated_interventions_excluded`, `state_distribution`, `stress_trend_7d`, `top_clusters`, `interventions` | `401`, network errors with retry |
| `GET /v1/export` | `SettingsScreen` | None | `text/csv` attachment (`aura_research_export.csv`) | `403 consent_missing` (if `research_use === false`) |

---

## 7. State Management Approach

No Redux or external state store is needed. Two focused React Context providers keep state predictable and easy to test:

1. **`SessionContext` (Persisted metadata + auth):**
   - Stores `{ userId, token, consents, region, gate, gateOverride }` in React state synced to `localStorage` (`aura.session.v1`) — strictly **never** storing raw media, journal text, or check-in payloads.
   - On boot, if a token exists, runs a lightweight `GET /v1/history?limit=1` probe; on `401`, wipes storage and routes to `/welcome`.
   - Exposes `startSession`, `updateConsents`, `updateSettings`, and `clearSession` (called on `DELETE /v1/me` or 401).
2. **`InterventionContext` (Ephemeral in-memory check-in & intervention loop):**
   - Holds `sessionId`, `latestCheckin` (`CheckinResponse`), `recommendations` (`RecommendedTrack[]`), `activeIntervention` (`{ interventionId, preEvent, track, target }`), `latestSummary` (`{ preEvent, postEvent, track, target, completion }`), and `persistentNegativeDismissedAt`.
   - Satisfies TRD §16 (*"keep a single current intervention object in memory so the post check-in links correctly"*).
   - Cleared automatically on `clearSession` or when starting a fresh check-in.

---

## 8. Privacy and Safety Safeguards

1. **Strict Consent-Before-Capture (FR-10, PRD §10.1):**
   - Camera and microphone capture hooks check `consents.camera` / `consents.microphone` before calling `navigator.mediaDevices.getUserMedia`.
   - Revoking camera or microphone consent in Settings immediately invokes `.stop()` on all active `MediaStreamTrack`s and clears any in-memory preview references.
2. **Zero Raw Media Persistence (PRD §10.2, AGENT_RULES #11):**
   - Captured JPEG `Blob`s and WAV `Blob`s live only in component/hook memory during the check-in request, are appended to `FormData`, and references are nulled immediately in a `finally` block after `fetch` resolves/rejects.
   - Never stored in `localStorage`, `sessionStorage`, `IndexedDB`, React Context persistence, or `console.*` logs.
   - Text is only captured if `consents.text === true`, and the UI truthfully reflects `consents.store_text` (*"Discarded after inference"* vs *"Stored with your opt-in consent"*).
3. **Payload & Media Format Enforcement (FR-01, `config.yaml`):**
   - **Camera:** Captures 1 frame every ~700 ms (up to 6 frames max) onto an offscreen `224×224` `<canvas>`, encodes `image/jpeg` at quality `0.8` (retrying at `0.6` if a frame exceeds `204,800` bytes).
   - **Microphone:** Records up to `3.0 s` via Web Audio API, downmixes to mono, linear-resamples to `16,000 Hz`, and encodes 16-bit PCM WAV (`96,044` bytes for 3 s, well below `204,800` bytes).
   - **Text:** Enforces `maxLength={2000}`.
   - **Total body pre-check:** Estimates `FormData` payload size before upload to fail fast if > `2,097,152` bytes.
4. **Safety Overrides (FR-12, TRD §12):**
   - If `CheckinResponse.safety.flag === "crisis_language"`, the UI immediately blocks music recommendations/playback, skips any `completeIntervention` call (if triggered during a post-check-in), and navigates to `/support` displaying `resources` (`notice`, `global_resources`, `regional_resources`).
   - If `safety.flag === "persistent_negative"`, shows `PersistentNegativeBanner` with non-diagnostic wording and regional resources without blocking normal app use.
5. **Simulated Content Transparency (AGENT_RULES #16):**
   - Any response with `stub === true` or track with `source === "SIMULATED"` displays an unmistakable `SIMULATED` pill and explanatory note.
   - Simulated tracks never mount a fake audio `<audio>` player or pretend audio is playing.

---

## 9. Dependency Installation Plan

Lightweight dependencies sized for the 7.75 GB RAM laptop (no heavy ML, CSS-in-JS, or UI-kit suites):

- **Production dependencies:**
  - `react`, `react-dom`
  - `react-router-dom`
  - `recharts`
  - `lucide-react`
- **Development & test dependencies:**
  - `vite`, `@vitejs/plugin-react`
  - `typescript`, `@types/react`, `@types/react-dom`
  - `vitest`, `jsdom`, `@testing-library/react`, `@testing-library/jest-dom`, `@testing-library/user-event`
  - `eslint`, `@eslint/js`, `typescript-eslint` (lightweight static lint)

*(Commands will only be executed after you approve this plan.)*

---

## 10. Development Without Docker, MongoDB, or Trained ML Models

1. **Development-Only Mock API (`src/api/devMockTransport.ts`):**
   - Enabled **only** when `import.meta.env.DEV && import.meta.env.VITE_USE_MOCK_API === "true"` (dead-code-eliminated from `vite build`).
   - Implements the exact `/v1/*` routes, Pydantic schemas, `config.yaml` thresholds, crisis keyword simulation, 200-char/200KB checks, `stub: true` check-in predictions, `source: "SIMULATED"` track catalog (no playable audio), reward math, and `GET /v1/export` CSV so every screen can be developed and interacted with on this laptop without Docker, MongoDB, or `.pt` weights.
   - Displays a fixed top bar badge: **`DEV MOCK API ACTIVE — All predictions and tracks are SIMULATED`**.
2. **Real FastAPI Integration Mode (`VITE_USE_MOCK_API=false`):**
   - Vite dev server proxies `/v1` and `/health` to `http://127.0.0.1:8000` so the frontend works seamlessly against a running local FastAPI server (or future Docker Compose stack) with zero CORS issues.

---

## 11. Testing and Verification Plan

### Automated Tests (Vitest + React Testing Library)
1. **`wavEncoder.test.ts`:** Verifies mono 16 kHz 16-bit PCM WAV header (`RIFF`/`WAVE`, sample rate `16000`, channels `1`), 3 s clamp (`96,044` bytes ≤ `204,800`), and resampling accuracy.
2. **`onboarding.test.tsx`:** Verifies 18+ checkbox gate, non-clinical disclaimer presence, per-sensor consent toggles, `POST /v1/auth/start` payload, and `400` error handling.
3. **`checkinAndConsent.test.tsx`:**
   - Unconsented camera/mic controls are never mounted and `getUserMedia` is never called.
   - Consenting mounts capture UI, shows `REC` indicator, stops all `MediaStreamTrack`s after capture or unmount.
   - Permission-denied camera/mic falls back gracefully to text/self-report.
   - Empty submission prevented; `422 no_modalities`, `413 payload_too_large`, `503 model_unavailable`, and network error banners render cleanly.
   - Verifies zero raw frames/audio written to `localStorage`/`sessionStorage`.
4. **`safetyOverride.test.tsx`:**
   - `safety.flag === "crisis_language"` on pre or post check-in immediately routes to `/support`, shows helpline resources, and prevents music recommendation fetch or playback.
   - `safety.flag === "persistent_negative"` renders non-clinical supportive banner.
5. **`interventionFlow.test.tsx`:**
   - End-to-end mocked API flow: Check-in Result (`CircumplexPlot`, `ConfidenceBars`, `stub` badge) → Recommendations → `SIMULATED` track shows unavailable-audio notice + breathing/timer (never fakes audio) → Post Check-in + 1–5 star rating → Summary before/after shift + reward.
6. **`dashboardAndSettings.test.tsx`:**
   - Dashboard renders timeline, state distribution, top clusters, history, and excluded-simulated counts (plus empty state when `total_events === 0`).
   - Settings updates consents (`PUT /v1/me/consents`), updates region/gate (`PUT /v1/me/settings`), triggers CSV export (`GET /v1/export`, handling `403` when `research_use` is off), and `DELETE /v1/me` wipes local state and returns to `/welcome`.

### Build, Backend Preservation & Browser Verification
1. **Frontend Type-Check & Build:** `cd frontend && npm run typecheck && npm test && npm run build`
2. **Backend Regression Check:** Re-run `cd backend && ..\.venv\Scripts\python.exe -m pytest -v` and `ruff check` to confirm all 93 existing backend tests remain green.
3. **Live Browser Walkthrough (via browser tool):** Start Vite dev server (with `VITE_USE_MOCK_API=true` and, if desired, a transient test-harness run against FastAPI `TestClient`/uvicorn if available without Docker) and walk through Welcome → Consent → Check-in → Result → Player/Breathing → Post Check-in → Rating → Summary → Dashboard → Settings → Support → Delete Data, capturing screenshots for [walkthrough.md](file:///C:/Users/Admin/.gemini/antigravity/brain/6500b93a-3e77-420d-a05a-d6114dec8f7a/walkthrough.md).
