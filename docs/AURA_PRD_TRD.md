# AURA: Product Requirements (PRD) and Technical Requirements (TRD)

**Project:** AURA (Adaptive Unified Responsive Affective Therapeutic Ecosystem)
**Document version:** 1.0 (2026-12-19)
**Source:** Sinha, Adiga, Shabarish B, Kavitha D N, Rajendra A. B., "AURA: An Intelligent Music-Based Emotion Regulation Ecosystem Using Multi-Modal Affective Computing" (conceptual framework paper, no implementation or results).
**Team:** 2 people. **A** = ML. **B** = app and backend. **Context:** course project, 30 days (Day 1 = Sat 2026-12-19, Day 30 = Sun 2027-01-17), with a possible product launch afterwards.

---

## 0. How to use this document (read first, especially if you are an AI agent)

1. This file is the single source of truth. Build what it says. Do not add features that are not listed.
2. Items marked **[Decision]** fill gaps the paper leaves open. They are the team's current choices: follow them, and if you think one is wrong, say so and propose a change instead of silently deviating.
3. Items marked **[MVP]** must ship by Day 30. Items marked **[Stretch]** are built only if the MVP is done and tested.
4. Never fabricate results, accuracy numbers, user data or datasets. Anything simulated must be labelled `SIMULATED` in code, file names and reports.
5. Never store raw camera frames or raw audio (see PRD §10). Never commit datasets, model weights over 50 MB, secrets or `.env` files.
6. Keep every threshold, weight and hyperparameter in one config file (`backend/config.yaml`, TRD §15). No magic numbers in code.
7. Write tests alongside code (TRD §17). A feature is done only when it meets its acceptance criteria and its tests pass.
8. Work in this order: contracts (API schema, DB schema) → ML modules behind stable Python interfaces → backend orchestration → frontend → evaluation. Stub what is not ready (return fixed values) so the others are never blocked.
9. When something is unclear, check TRD §19 (decisions log) first, then ask. Do not guess silently.
10. This product is **not a medical device** and gives **no diagnosis**. Keep that framing in all UI copy.
11. Cross-references: "PRD §n" and "TRD §n" point into Part I and Part II. A bare "§n" inside a part means that same part. "paper §n" means the source paper.

---

# PART I: PRODUCT REQUIREMENTS (PRD)

## 1. Overview

AURA is a closed-loop app that estimates a user's emotional state in real time from face, speech, text and (optionally) typing behaviour, places it on the valence–arousal plane (Russell's circumplex model), picks music intended to move the user toward a target state, and learns from the user's rating and measured emotional shift.

Loop: **sense → fuse → classify state → choose target → recommend music → play → re-sense → reward → personalize.**

## 2. Problem and opportunity

- Emotion detection tools do not deliver any intervention. Music recommenders do not know how the user actually feels. Neither closes the loop or personalizes over time (paper §1, §2.4).
- AURA combines four things in one system: (i) multimodal non-invasive emotion estimation, (ii) target-state specification in V-A space, (iii) reward shaped from explicit ratings and measured affective shift, (iv) optional proactive intervention from a trend predictor.

## 3. Goals, non-goals and success metrics

### 3.1 Goals
- **G1 [MVP]** Estimate V-A and one of four states (Stress, Calm, Focus, Fatigue) from at least face + text + speech, with graceful handling of missing modalities.
- **G2 [MVP]** Recommend a track whose affective profile moves the user toward a target state, and measure the effect (ΔV, ΔA) after listening.
- **G3 [MVP]** Learn user preferences from rating + measured shift and visibly improve recommendations across sessions.
- **G4 [MVP]** Be privacy-first and non-clinical: explicit consent per sensor, no raw media stored, one-tap data deletion, escalation to professional help on persistent negative patterns.
- **G5 [Stretch]** Predict the next emotional state and trigger proactive interventions.

### 3.2 Non-goals
- Clinical diagnosis, treatment claims or replacing professional care.
- Physiological sensing (HR, HRV, EDA, EEG) and wearables. The architecture stays extensible, but nothing is built for them.
- LLM conversational features, workplace/education dashboards, multi-tenant admin tools.
- Native mobile builds. Web is the target (see TRD §16).
- Streaming-service integration (Spotify etc.). Music comes from a local DEAM-based catalog (see TRD §4.4 and §9).

### 3.3 Success metrics
These are **targets for the team to check**, not claims. The paper has no results.

| Metric | Target | How measured |
|---|---|---|
| Fused vs best unimodal macro-F1 | Fused ≥ best unimodal on the held-out sets | Offline eval (TRD §17) |
| Check-in latency | p50 ≤ 2 s, p95 ≤ 4 s on a 4-core CPU server | Load test script |
| Missing-modality robustness | No crash, valid output with any non-empty subset of modalities | Unit + API tests |
| Intervention effect | Mean effective shift (TRD §10.2) > 0 for AURA vs a random-track control in the pilot | Pilot study, paired test |
| Usability | SUS ≥ 68 (commonly cited average benchmark) | Pilot questionnaire |
| Privacy | 0 raw media files persisted; delete-my-data removes all user records | Automated test + manual audit |

## 4. Users and use cases

### 4.1 Primary persona
A student or office worker (18+) with academic or work stress, using a laptop with webcam and microphone, who wants a short, low-effort way to check in on their mood and get music that helps them reset or focus.

### 4.2 Use cases
1. **Check-in and calm down:** the user checks in while stressed, gets Stress detected and a calming track, rates it, and sees the shift.
2. **Reset when tired:** Fatigue detected, user gets a gently energizing track toward Focus.
3. **Journal-only mode:** the user denies camera and microphone and checks in with text only.
4. **Review:** the user opens the dashboard to see mood timeline, stress trends and which music helped.
5. **Leave:** the user deletes all their data.

### 4.3 Users must be 18+
The pilot study and product are adult-only. Show an age confirmation at onboarding. **[Decision]**

### 4.4 Content source
Music comes from the DEAM dataset clips (45 s excerpts). **[Decision]** Fine for the course prototype; check licence terms before any public launch (see PRD §4.5).

### 4.5 Licensing watch-list (product launch blocker)
| Asset | Concern |
|---|---|
| AffectNet, IEMOCAP, DEAM, RAVDESS | Research or non-commercial terms. Check each licence before any commercial use of the data or models trained on it. |
| Spotify API | Terms restrict ML use of its data. Not used. |
| GoEmotions | Check the licence in the dataset card. |

Keep a `LICENSES.md` listing each dataset, its licence, access date and whether the model weights derived from it may be shipped commercially.

## 5. Scope

| Area | MVP | Stretch | Out |
|---|---|---|---|
| Face emotion (ResNet-50) | ✅ | | |
| Text emotion (DistilBERT) | ✅ | | |
| Speech emotion (CNN-BiLSTM) | ✅ | | |
| Behavioral (keystroke) model | Interface stub only | Train + enable | |
| Dynamic weighted fusion | ✅ | | |
| V-A mapping + 4 states | ✅ | | |
| Music engine (DEAM + kNN/cosine) | ✅ | | |
| Reward + preference learning | ✅ simple weighted update (TRD §10) | Policy-gradient RL | |
| Dashboard (timeline, trends, history) | ✅ | | |
| Consent, privacy, safety layer | ✅ | | |
| Guided breathing micro-intervention | ✅ simple timer UI | | |
| LSTM trend prediction | | ✅ on simulated then real data | |
| Physiological sensors | | | ✅ out |
| LLM chat | | | ✅ out |

## 6. User flows

### 6.1 Onboarding
1. Welcome + "not a diagnosis" statement + age confirmation (18+).
2. Consent screen: separate toggles for **camera**, **microphone**, **text/journal**, **typing behaviour** (off by default, stub only in MVP). Link to what is stored and what is not.
3. Browser permission prompts only for the sensors the user enabled.
4. Optional quick calibration: user moves a "How do I feel?" valence-arousal slider (used as ground truth, §6.4).

### 6.2 Check-in
1. User taps **Check in**. App records a 3–5 s window: webcam frames (if allowed), 3 s audio (if allowed), optional typed line.
2. Results screen: detected state (or "unclear"), V-A point on a circumplex plot, per-modality confidence bars, the target state.
3. "Play music for me" leads to the music flow. "Skip" is always possible.

### 6.3 Music intervention
1. App fetches recommendations and plays the top track (45 s clip), with a pause and skip control.
2. A **breathing prompt** can be shown alongside (optional).
3. After playback: **post check-in** (another 3–5 s capture) and a **1–5 star rating**.
4. Results: before/after V-A points, effective shift, and reward (shown in plain language: "This helped / didn't help").

### 6.4 Manual self-report
At any check-in the user can set a V-A slider. If provided it is stored as `self_report` and used for per-user calibration (§6.5), never as a fused input.

### 6.5 Per-user calibration
After at least 10 check-ins that include a self-report, adjust the user's state-confidence gate within ±0.1 of the 0.6 default (paper §3.3). **[Decision]** Rule: if the user's ambiguous-rate is above 50%, lower the gate by 0.05 (min 0.5). If the user's label-vs-self-report disagreement is above 40%, raise it by 0.05 (max 0.7).

### 6.6 Dashboard
Emotion timeline (V and A over time), state distribution, stress trend, intervention history with effective shift and rating, and a "what helps you" list (top genres/clusters by average reward).

### 6.7 Safety escalation
- If text contains crisis language (TRD §12), show crisis resources immediately and do not start music.
- If persistent negative patterns are detected (TRD §12), show a gentle "consider talking to a professional" message with region-configurable resources.

### 6.8 Delete my data
Settings has **Delete all my data**: removes the user and all linked records, then logs out.

## 7. Functional requirements

Each requirement has an ID and acceptance criteria (AC).

| ID | Requirement | Acceptance criteria |
|---|---|---|
| **FR-01** [MVP] | Capture face frames, audio and text in a check-in window | AC: 3–5 s window; 1–6 JPEG frames at ≤224×224; 3 s mono 16 kHz audio; text ≤ 2,000 chars; any subset allowed |
| **FR-02** [MVP] | Per-modality inference for face, speech, text | AC: each returns 8-class probabilities + confidence; works standalone via module API (§5 TRD) |
| **FR-03** [MVP] | Dynamic weighted fusion with missing-modality renormalization | AC: weights sum to 1 (±1e-6); absent modality has weight 0; empty set returns error `no_modalities` |
| **FR-04** [MVP] | V-A mapping and 4-state classification with ambiguity handling | AC: all test vectors in TRD §17.2 pass; ambiguous states store continuous V-A with `state="ambiguous"` |
| **FR-05** [MVP] | Target-state selection | AC: Stress→Calm, Fatigue→Focus, Calm/Focus→maintain (TRD §9.1) |
| **FR-06** [MVP] | Music recommendation by cosine similarity with preference prior | AC: returns N ranked tracks with scores; ranking changes after feedback in a controlled test |
| **FR-07** [MVP] | Post-intervention re-assessment | AC: post check-in linked to the pre check-in and intervention |
| **FR-08** [MVP] | Reward computation and preference update | AC: reward formula and update match TRD §10; unit tests cover R<0 penalty and cold restart |
| **FR-09** [MVP] | Dashboard | AC: timeline, state distribution, intervention history render from real stored data |
| **FR-10** [MVP] | Consent per sensor | AC: no sensor is captured without recorded consent; revoking consent stops capture immediately |
| **FR-11** [MVP] | Delete my data | AC: after deletion, no document with the user id exists in any collection |
| **FR-12** [MVP] | Safety layer: crisis language + persistent negative pattern | AC: TRD §12 test cases pass |
| **FR-13** [MVP] | Breathing micro-intervention | AC: 4-4-4-4 box breathing animation with timer, launchable from results |
| **FR-14** [MVP] | Manual self-report slider | AC: stored with the event; not used in fusion |
| **FR-15** [Stretch] | Behavioral (keystroke) model | AC: 15 features, logistic regression, binary stress/no-stress, adds a 4th modality to fusion |
| **FR-16** [Stretch] | LSTM next-state prediction and proactive prompt | AC: MAE/accuracy reported on a labelled hold-out; training data origin clearly marked |
| **FR-17** [MVP] | Pilot-study export | AC: CSV export of anonymized events and interventions for analysis, only for participants who consented to research use |

## 8. Screens (wireframe list)

1. Welcome and age check
2. Consent (per-sensor toggles)
3. Home (big **Check in** button, last state, streak)
4. Check-in capture (camera preview if enabled, audio level meter, text box, self-report slider)
5. Result (state, V-A circumplex plot, modality confidences, target)
6. Player (track, progress, breathing prompt, skip)
7. Post-check-in + rating
8. Intervention summary (before/after V-A, shift, "helped?" message)
9. Dashboard (timeline, distribution, history, what helps)
10. Settings (sensor toggles, delete data, region for helplines, export for research)
11. Safety/support screen

## 9. Non-functional requirements

| Area | Requirement |
|---|---|
| Performance | Check-in latency per PRD §3.3. Models loaded once at startup. |
| Reliability | Any modality failure degrades gracefully to the remaining ones. |
| Privacy | §10 of this PRD (below) and TRD §12. |
| Security | HTTPS only in deployment; JWT auth; input size limits; rate limiting; no secrets in repo. |
| Accessibility | Keyboard-navigable, labelled controls, sufficient contrast, results never conveyed by colour alone. |
| Observability | Structured logs without PII; per-modality latency metrics. |
| Portability | `docker compose up` brings up backend + MongoDB + frontend build. |

## 10. Privacy, ethics and safety (product rules)

1. **Consent first.** Each sensor has its own recorded consent. Camera and microphone are off until the user turns them on.
2. **No raw media stored.** Frames and audio are processed in memory and discarded. Only derived outputs are stored: per-modality probabilities and confidences, fused V-A, state, timestamps.
3. **Text is not stored by default.** Only derived outputs are stored. Storing journal text is opt-in. **[Decision]**
4. **Pseudonymous users.** No email or name is required. A random user id is issued on consent. **[Decision]**
5. **Non-clinical language.** States are "approximate affective states used for music selection" (paper §3.3). Never say "diagnosis", "depression", "anxiety disorder" in UI.
6. **Escalation.** Persistent negative patterns and crisis language trigger support resources (TRD §12).
7. **Bias disclosure.** Document that emotion models trained on acted or Western-centric datasets can perform unevenly across demographics. Include a model card (TRD §17.5).
8. **Research ethics.** The pilot needs the instructor's or institution's approval and written informed consent before any participant uses the app.

## 11. Release plan (30 days)

See the timeline in TRD §20. Milestones:

| Date | Day | Milestone |
|---|---|---|
| Dec 21 | D3 | Scope locked, dataset access requested |
| Dec 28 | D10 | Three modality models trained |
| Jan 4 | D17 | Pipeline works end to end (API check-in → recommendation → feedback) |
| Jan 10 | D23 | App feature-complete (feature freeze) |
| Jan 17 | D30 | Final delivery: code, report, demo, pilot results |

## 12. Risks

| Risk | Impact | Mitigation |
|---|---|---|
| Dataset approval delays (AffectNet, IEMOCAP, DEAM) | Blocks training | Request on Day 1. Fallbacks: FER2013/FERPlus for face, RAVDESS (open) for speech, GoEmotions (open) for text, FMA/Free Music Archive subset for tracks if DEAM is delayed |
| 2 people for this scope | Schedule slip | MVP/Stretch split; cut stretch first; A pairs with B on backend integration D14–17 |
| Poor real-world accuracy (acted datasets) | Weak demo | Per-user calibration, self-report slider as ground truth, honest cross-dataset reporting |
| Latency | Poor UX | Window-based inference, small models, models loaded once |
| Privacy/ethics issues | Blocks pilot | Consent design, no raw storage, ethics approval |
| Licensing | Blocks product launch | `LICENSES.md`, plan to retrain on licensed or self-collected data before launch |
| Browser camera/mic support | Capture bugs | Test on Chrome and Firefox early (D4–6); fallback to text-only mode |

## 13. Assumptions and open questions

- Team: 2 people. Course project first, product later (answered by the team).
- Platform assumed: web app (desktop browser with webcam/mic). Confirm.
- Instructor/institution requirements for the pilot (consent form, minimum participants) are unknown. Ask early.
- Target region for helpline resources is unknown. Make it a setting.

---

# PART II: TECHNICAL REQUIREMENTS (TRD)

## 1. Architecture

```
Frontend (Flutter web)
   │  HTTPS (REST, JSON + multipart)
   ▼
FastAPI gateway (async) ── auth, validation, rate limit
   │
   ├─ Inference layer (loaded once at startup)
   │     face.py   speech.py   text.py   behavior.py (stub in MVP)
   │
   ├─ Fusion service        (dynamic weighted fusion, Eq. 1–2)
   ├─ State service         (V-A map Eq. 3, thresholds Table 3, ambiguity gate)
   ├─ Recommender           (DEAM features, target mapping, cosine/kNN, prior)
   ├─ Feedback service      (reward, preference update, penalties)
   ├─ Safety service        (crisis keywords, persistent-negative rule)
   ├─ Trend service         (LSTM, Stretch)
   │
   └─ MongoDB (users, consents, sessions, emotion_events, interventions, preferences, tracks)
```

Layers map to the paper's Fig. 2: Sensing, Intelligence, Therapeutic Intervention, Feedback and Adaptation, Predictive and Preventive (Stretch), Insight and Reflection (dashboard), Safety and Extensibility.

Runs server-side for MVP. Moving inference on-device is a future privacy improvement.

## 2. Tech stack

| Layer | Choice |
|---|---|
| Frontend | Flutter (web first) + `fl_chart`. **[Decision]** If neither of you knows Flutter, use React + Vite + Recharts instead. The API contract is identical, so this does not affect the rest. |
| API | Python 3.11, FastAPI (async), Uvicorn, Pydantic v2 |
| ML | PyTorch, torchvision, HuggingFace Transformers (DistilBERT), librosa, OpenCV, MediaPipe, scikit-learn, NumPy, pandas |
| Serving | Models loaded at startup; optional ONNX Runtime export for CPU speed |
| DB | MongoDB 7 (Motor async driver) |
| Experiment tracking | Weights & Biases or MLflow (either) |
| DevOps | Docker, Docker Compose, GitHub Actions (lint + tests) |
| Testing | pytest, pytest-asyncio, httpx; Flutter widget tests |

## 3. Repository layout

```
aura/
├── README.md
├── LICENSES.md
├── docker-compose.yml
├── docs/
│   ├── AURA_PRD_TRD.md          # this file
│   ├── MODEL_CARDS.md
│   └── PILOT_PROTOCOL.md
├── backend/
│   ├── config.yaml              # all thresholds/hyperparameters (§15)
│   ├── app/
│   │   ├── main.py
│   │   ├── api/                 # routers: auth, checkin, recommend, interventions, history, me
│   │   ├── schemas/             # Pydantic request/response models
│   │   ├── services/            # fusion.py state.py recommender.py feedback.py safety.py trend.py
│   │   ├── inference/           # face.py speech.py text.py behavior.py (common interface)
│   │   ├── db/                  # mongo.py, repositories
│   │   └── core/                # config.py, security.py, logging.py
│   └── tests/
├── ml/
│   ├── data/                    # NOT committed; scripts to download/prepare
│   ├── training/{face,speech,text,behavior,music,trend,calibration}/
│   ├── notebooks/
│   └── artifacts/               # exported weights (git-lfs or release assets), calibration JSON
├── frontend/
└── scripts/                     # seed_tracks.py, simulate_sequences.py, load_test.py
```

## 4. Data and label space

### 4.1 Common 8-class label space **[Decision]**

All modality classifiers output probabilities over the same 8 classes, in this fixed order:

`["neutral", "happy", "sad", "angry", "fear", "disgust", "surprise", "calm"]`

Shared label space is what makes the fusion layer (Eq. 1) well-defined across heterogeneous datasets.

### 4.2 Dataset → common label mapping

| Dataset | Used for | Mapping to common 8 |
|---|---|---|
| AffectNet (≈450k images per paper) | Face | neutral→neutral, happy→happy, sad→sad, anger→angry, fear→fear, disgust→disgust, surprise→surprise, contempt→disgust. `calm` has no face examples: the face model's `calm` output stays near zero. Also uses AffectNet's valence/arousal for the regression head. |
| RAVDESS | Speech | neutral, calm, happy, sad, angry, fearful→fear, disgust, surprised→surprise (direct) |
| IEMOCAP | Speech | neutral, happy+excited→happy, sad, angry+frustrated→angry, fear→fear, disgust→disgust, surprise→surprise. Drop other labels. |
| GoEmotions (≈58k samples, 27 labels + neutral) | Text | See §4.3 |
| DEAM | Music | Continuous valence/arousal (1–9) and audio clips. Normalize to [-1, 1] with `(x − 5) / 4`. |
| Custom keystroke data [Stretch] | Behavior | Binary stress / no-stress from self-report |

### 4.3 GoEmotions mapping (27 → 8) **[Decision]**

| Common class | GoEmotions labels |
|---|---|
| happy | admiration, amusement, approval, caring, desire, excitement, gratitude, joy, love, optimism, pride |
| calm | relief |
| sad | disappointment, embarrassment, grief, remorse, sadness |
| angry | anger, annoyance, disapproval |
| fear | fear, nervousness |
| disgust | disgust |
| surprise | confusion, curiosity, realization, surprise |
| neutral | neutral |

Samples can have several labels. Map each label, then build a **soft target** by normalizing the counts per common class, and train with soft-label cross-entropy.

### 4.4 Music catalog
- Download DEAM audio + annotations. Precompute a feature vector per track (§9.2) and store in MongoDB `tracks`. Store the audio files on disk or object storage, served via `GET /v1/tracks/{id}/audio`.
- Track `style_cluster` (pseudo-genre): use DEAM metadata genre if present, else KMeans (k=8) on standardized features. **[Decision]**

## 5. Modality models

All modality modules implement the same interface:

```python
class ModalityResult(TypedDict):
    probs: list[float]        # length 8, sums to 1, order from §4.1
    confidence: float         # max calibrated softmax probability
    extra: dict               # e.g. {"va": [v, a]} for face

class ModalityModel(Protocol):
    name: str
    def predict(self, payload) -> ModalityResult | None: ...
    # returns None if payload is missing/unusable (e.g. no face found)
```

### 5.1 Face
- **Pipeline:** MediaPipe face detection → crop with margin → resize 224×224 → normalize → ResNet-50 (ImageNet-pretrained, fine-tuned).
- **Heads:** 8-way classifier + 2-unit V-A regressor (tanh).
- **Training (paper Table 2):** AffectNet, lr 1e-4, batch 64, 30 epochs. Loss = CE + 0.5·MSE on V-A where V-A labels exist. AdamW, cosine schedule, light augmentation (flip, small rotation, colour jitter).
- **Multi-frame:** average probabilities over detected frames in the window. No face found in any frame → return `None`.
- **Compute fallback:** if GPU time is short, train on a class-balanced subset (e.g. 50k images) and say so in the model card.

### 5.2 Speech
- **Features:** 3 s window at 16 kHz mono. 40 MFCC (n_fft 1024, hop 512 → ~94 frames). Optionally stack pitch (f0) and spectral centroid/rolloff as extra channels.
- **Model (paper Table 2):** CNN-BiLSTM. 2–3 conv blocks (Conv→BN→ReLU→MaxPool) → BiLSTM (hidden 128) → dense → 8 classes.
- **Training:** RAVDESS + IEMOCAP, lr 5e-4. Augment with noise (SNR 5–20 dB), small pitch/time shift. Split **by speaker**, never by clip.
- **Quality gate:** if RMS energy is below a silence threshold, return `None`.

### 5.3 Text
- **Model:** `distilbert-base-uncased` fine-tuned, max length 128, classification head on 8 classes.
- **Training (paper Table 2):** GoEmotions with §4.3 soft targets, lr 2e-5, batch 32, 10 epochs.
- **Empty or whitespace-only text** → `None`.

### 5.4 Behavioral [Stretch; stub in MVP]
- **Stub:** `predict()` returns `None` always, and the fusion service already accepts a `behavior` entry.
- **When built (paper Table 2):** logistic regression, C=1.0, 15 statistical features, binary stress/no-stress. To plug into the 8-class fusion, map `p(stress)` to a pseudo-distribution: `stress → angry/fear/sad` weights (0.3, 0.4, 0.3), no-stress → `neutral/calm` (0.5, 0.5). **[Decision]**
- **15 features:** inter-key interval mean, std, median, p90; key hold mean, std; backspace rate; typing speed (chars/min); pause count (>1 s); pause ratio; burst count; burst length mean; error-correction rate; session duration; characters typed.
- **Data:** needs a custom collection. Do not start before the MVP is done.

## 6. Calibration

- After training, fit **temperature scaling** per modality on the validation set (single scalar T minimizing NLL). Save `ml/artifacts/calibration.json`: `{"face": T_f, "speech": T_s, "text": T_t}`.
- At inference: `probs = softmax(logits / T)`, `confidence = max(probs)`.
- Report Expected Calibration Error (ECE) before/after in the model card.
- Fusion weights (§7) are only meaningful if confidences are calibrated.

## 7. Fusion

Paper Eq. 1–2:

```
E_fused = Σ_i  w_i · e_i          with Σ w_i = 1
w_i     = c_i / Σ_{j ∈ A} c_j     where A = set of active (non-None) modalities
c_i     = max softmax probability of modality i (calibrated)
```

- `e_i` = the modality's 8-d probability vector. **[Decision]** (All modalities share one label space, so no projection layers are needed.)
- Missing modality (camera blocked, mic absent, empty text): weight 0, and the rest are renormalized.
- If `A` is empty: raise `no_modalities` (HTTP 422).
- Implementation must be a pure function: `fuse(results: dict[str, ModalityResult | None]) -> (E_fused, weights)`.

## 8. Valence–arousal mapping and state classification

### 8.1 Mapping f (paper Eq. 3)

```
(V, A) = (W_V · E_fused + b_V,  W_A · E_fused + b_A)       # linear, E_fused is 8-d
```

**[Decision]** Initialize `W` from V-A prototypes of the 8 classes, then optionally fine-tune on AffectNet V-A labels with MSE (using the face model's soft predictions as `E`). Clamp V and A to [-1, 1].

| Class | V | A |
|---|---|---|
| neutral | 0.0 | 0.0 |
| happy | 0.8 | 0.5 |
| sad | -0.7 | -0.4 |
| angry | -0.6 | 0.8 |
| fear | -0.7 | 0.7 |
| disgust | -0.6 | 0.3 |
| surprise | 0.2 | 0.8 |
| calm | 0.6 | -0.5 |

Prototype values are approximate positions on the circumplex and are tunable in `config.yaml`. `b_V = b_A = 0` initially.

### 8.2 Thresholds (paper Table 3)

| State | Valence | Arousal |
|---|---|---|
| Stress | V < −0.1 | A > 0.2 |
| Calm | V > 0.1 | −0.2 ≤ A ≤ 0.2 |
| Focus | V > 0.1 | A > 0.2 |
| Fatigue | any | A < −0.2 |

The paper's thresholds leave gaps (e.g. V in [−0.1, 0.1] with A > 0.2, or V < −0.1 with A in [−0.2, 0.2]). These are **ambiguous** regions.

### 8.3 Confidence gate and ambiguity (paper §3.3)

```python
def classify(V, A, state_conf, gate=0.6):
    region = region_of(V, A)              # per Table 3, or None
    if region is None or state_conf <= gate:
        return "ambiguous"
    return region
```

- **`state_conf` [Decision]:** `Σ_i w_i · c_i` (weighted mean of active modality confidences).
- `gate` default 0.6 (per-user adjustable ±0.1, §6.5 of PRD).
- Ambiguous events are stored with continuous V-A and `state = "ambiguous"`. They are still used for recommendations through their continuous V-A.

## 9. Recommendation engine

### 9.1 Target selection **[Decision]**

State centroids (tunable): Stress (−0.4, 0.5), Calm (0.5, 0.0), Focus (0.4, 0.5), Fatigue (−0.2, −0.5).

| Current state | Mode | Target state |
|---|---|---|
| Stress | regulate | Calm |
| Fatigue | regulate | Focus |
| Calm | maintain | (current V-A) |
| Focus | maintain | (current V-A) |
| Ambiguous | regulate | nearest centroid to the current V-A is treated as the state, then rule above |

Target V-A: `(V*, A*) = midpoint((V, A)_current, centroid(target))` in regulate mode (paper §3.4), or the current V-A in maintain mode.

### 9.2 Track features
Per track, precompute with librosa and store: tempo (BPM), RMS energy mean/std, spectral centroid/rolloff/flux means, onset rate (rhythm proxy), MFCC means (13), zero-crossing rate mean. Standardize each feature using the catalog mean/std, then L2-normalize the full vector (paper §3.4).

### 9.3 Mapping V-A to a target feature vector u
**[Decision]** Train a ridge/small-MLP regressor `g: (V, A) → feature vector` on DEAM (inputs: annotated V-A normalized to [-1, 1], outputs: standardized features). Then `u = L2norm(g(V*, A*))`.
Fallback if `g` is weak: rank tracks by Euclidean distance in V-A space using DEAM annotations, and keep the same preference prior.

Also train the paper's DEAM regression `h: features → (V, A)` (Yang et al. approach) for diagnostics and to score tracks without annotations. Report MAE/RMSE.

### 9.4 Scoring and ranking

```
sim(u, m)  = (u · m) / (‖u‖ ‖m‖)           # paper Eq. 4, vectors L2-normalized
base       = (sim + 1) / 2                  # map [-1,1] to [0,1]  [Decision]
prior      = affinity[style_cluster] · bpm_factor
bpm_factor = exp(-0.5 · ((bpm − bpm_pref) / bpm_tol)²)
score      = base · prior · (1 − track_penalty)
```

- Defaults for a new user: `affinity = 0.5` for all clusters, `bpm_pref` = catalog median, `bpm_tol` = 30.
- Retrieval: kNN (cosine) over the catalog to get the top 50, then re-rank with the prior and return the top N. Use `sklearn.neighbors.NearestNeighbors(metric="cosine")`. This satisfies both the paper's "kNN" (implementation table) and "cosine similarity" (Eq. 4) descriptions.
- Diversity: do not return the same track twice in a row; exclude tracks played in the last 5 interventions unless the catalog is small.

## 10. Feedback, reward and personalization

### 10.1 Reward (paper §3.5)

```
R = α · r_explicit + β · ΔV_eff + γ · ΔA_eff
r_explicit = (stars − 1) / 4                   # in [0, 1]
defaults: α = 0.4, β = 0.3, γ = 0.3
```

### 10.2 Effective shifts **[Decision, important]**

The paper defines `ΔV = V_post − V_pre` and `ΔA = A_post − A_pre` as signed shifts. For Stress → Calm, success means **arousal goes down**, so a signed `ΔA` would punish the correct outcome. So the reward uses shifts **toward the target**:

```
ΔV_eff = ( |V* − V_pre| − |V* − V_post| ) / 2
ΔA_eff = ( |A* − A_pre| − |A* − A_post| ) / 2
```

Both are in [−1, 1] and are positive when the user moved closer to the target. Always **also store the raw signed ΔV and ΔA** (these are the metrics reported in the evaluation, paper §6.2). Here `(V*, A*)` is the target from §9.1.

### 10.3 Preference update (MVP)
**[Decision]** Replace the paper's gradient step (Eq. 5) with a simple, debuggable weighted update:

```
η_t = η_0 · decay^t           # η_0 = 0.2, decay = 0.95 per intervention (exponential schedule)
affinity[cluster] ← clip(affinity[cluster] + η_t · R, 0.05, 1.0)
bpm_pref          ← bpm_pref + η_t · R · (track_bpm − bpm_pref)    # move toward liked tempos
```

- **Penalty:** if `R < 0`, set `track_penalty[track_id] = min(0.8, track_penalty + 0.3)` so that track scores lower next time.
- **Cold restart:** if the last 5 interventions all have `R < 0`, reset all `affinity` to 0.5 and `bpm_pref` to the catalog median (paper: "persistent negative rewards result in a cold-restart of genre preferences").
- Keep `θ_{t+1} = θ_t + η ∇R` as a **Stretch** policy-gradient variant only if time remains.

## 11. Trend prediction [Stretch]

Paper Eq. 6: `h_t = LSTM(s_{t−k:t−1}; θ)`, `ŝ_t = softmax(W_o h_t + b_o)`.

- **Input per step:** 6-d vector = one-hot of 4 states (ambiguous → zeros) + (V, A). Window k = 5.
- **Model:** 1-layer LSTM, hidden 64, linear + softmax over 4 states.
- **Data:** real sequences exist only after the pilot. Until then bootstrap from **SIMULATED** Markov sequences (script `scripts/simulate_sequences.py`). Everything trained on simulated data must say `SIMULATED` in file names, logs and reports. Never present simulated results as findings.
- **Trigger:** if `P(stress) + P(fatigue) > 0.6` for the next state, show a proactive suggestion (user can dismiss; rate-limit to 1 per 2 hours).
- **Metrics:** next-state accuracy, MAE/RMSE on V-A if regressing (paper Table 6).

## 12. Safety service

### 12.1 Crisis language (text input) **[MVP]**
- Check typed text before anything else. A conservative keyword/phrase list (config file) covers self-harm and suicide language in English. Match case-insensitively on normalized text.
- On a match: skip music, show the support screen immediately (§12.3), still store a derived event with `safety_flag = "crisis_language"` but **no text**.
- This list is a safety net and will miss things. The UI states that AURA is not a crisis service.

### 12.2 Persistent negative pattern **[MVP]**
Trigger the "consider talking to a professional" message if, over the last 7 days with at least 8 check-ins, **either**:
- the fraction of check-ins with `V < −0.1` is ≥ 60%, **or**
- the mean valence is below −0.3.

Show at most once per 3 days. **[Decision]** Wording: supportive, non-diagnostic.

### 12.3 Support resources
Configurable by region in `config.yaml`. Required: a global directory link (e.g. findahelpline.com) plus the national line for the user's chosen region. For India, Tele-MANAS (14416) is one such line. **Verify every number before release.** Always show "AURA is not a medical service".

## 13. API specification

Base path `/v1`. JSON unless noted. Auth: `Authorization: Bearer <JWT>` (except `/auth/*`). Errors: `{"error": {"code": "...", "message": "..."}}`.

### 13.1 Auth and consent
- `POST /auth/start` body `{"age_confirmed_18_plus": true, "consents": {"camera": bool, "microphone": bool, "text": bool, "behavior": bool, "store_text": bool, "research_use": bool}}` → `{"user_id": "...", "token": "..."}`
- `PUT /me/consents` same `consents` object → updated consents (revoke is immediate).
- `PUT /me/settings` `{"region": "IN", "gate_override": null}`
- `DELETE /me` → 204, deletes all data for the user (FR-11).

### 13.2 Check-in
`POST /checkin` (multipart/form-data)

| Field | Type | Notes |
|---|---|---|
| `session_id` | string, optional | Created if absent |
| `kind` | `"pre"` \| `"post"` \| `"standalone"` | `post` requires `intervention_id` |
| `intervention_id` | string, optional | For `post` |
| `frames` | 0–6 files, image/jpeg | ≤224×224 recommended, ≤200 KB each |
| `audio` | 0–1 file, audio/wav | 3 s, mono, 16 kHz, ≤200 KB |
| `text` | string, optional | ≤2,000 chars |
| `behavior` | JSON string, optional | Reserved, ignored in MVP |
| `self_report` | JSON string, optional | `{"valence": -1..1, "arousal": -1..1}` |

Only modalities the user consented to are processed. Others are ignored and listed in `skipped`.

Response 200:
```json
{
  "event_id": "evt_01H...",
  "modalities": {
    "face":   {"probs": {"neutral":0.1,"happy":0.05,"sad":0.2,"angry":0.5,"fear":0.1,"disgust":0.03,"surprise":0.02,"calm":0.0}, "confidence": 0.5, "va": [-0.55, 0.6]},
    "speech": null,
    "text":   {"probs": {"...": 0.0}, "confidence": 0.72}
  },
  "skipped": ["speech"],
  "weights": {"face": 0.41, "text": 0.59},
  "fused": {"valence": -0.42, "arousal": 0.48, "state": "stress", "state_confidence": 0.63, "ambiguous": false},
  "target": {"mode": "regulate", "state": "calm", "valence": 0.05, "arousal": 0.25},
  "safety": {"flag": null, "show_support": false}
}
```
Errors: `422 no_modalities`, `413 payload_too_large`, `403 consent_missing`.

### 13.3 Recommendations and interventions
- `GET /recommendations?event_id=evt_...&n=5` → `{"tracks":[{"track_id":"...","title":"...","score":0.81,"base":0.84,"prior":0.97,"bpm":92,"style_cluster":3,"duration_s":45,"audio_url":"/v1/tracks/.../audio","valence":0.3,"arousal":-0.1}]}`
- `POST /interventions` `{"pre_event_id":"evt_...","track_id":"...","target":{...}}` → `{"intervention_id":"int_..."}`
- `POST /interventions/{id}/complete` `{"post_event_id":"evt_...","rating":1..5}` → `{"delta":{"valence":0.35,"arousal":-0.28},"effective":{"valence":0.2,"arousal":0.14},"reward":0.46,"helped":true}`. Computes §10 and updates preferences atomically.
- `GET /tracks/{track_id}/audio` → audio stream.

### 13.4 History and insights
- `GET /history?from=...&to=...` → events with state and V-A.
- `GET /insights` → state distribution, 7-day stress trend, top clusters by mean reward, list of interventions with ratings and shifts.
- `GET /export` (only if `research_use` consent) → anonymized CSV.

### 13.5 Stretch
- `GET /prediction` → `{"next_state_probs": {...}, "proactive": bool}`.

## 14. Database schema (MongoDB)

All documents have `_id`, `created_at`. Indexes in bold.

**users** `{user_id, created_at, region, gate: 0.6, settings}` — **user_id** unique

**consents** `{user_id, camera, microphone, text, behavior, store_text, research_use, updated_at}` — **user_id** unique

**sessions** `{session_id, user_id, started_at}` — **user_id, started_at**

**emotion_events**
```json
{
  "event_id": "evt_...", "user_id": "...", "session_id": "...", "ts": "ISODate",
  "kind": "pre|post|standalone",
  "modalities": {"face": {"probs": [..8], "confidence": 0.5, "va": [v,a]}, "speech": null, "text": {...}},
  "weights": {"face": 0.41, "text": 0.59},
  "fused": {"valence": -0.42, "arousal": 0.48, "state": "stress", "state_confidence": 0.63},
  "self_report": {"valence": null, "arousal": null},
  "safety_flag": null,
  "text_stored": null
}
```
Indexes: **user_id + ts**, **event_id** unique. No raw media fields exist.

**interventions**
```json
{
  "intervention_id": "int_...", "user_id": "...", "pre_event_id": "...", "post_event_id": null,
  "track_id": "...", "target": {"mode":"regulate","state":"calm","valence":0.05,"arousal":0.25},
  "rating": null, "delta": {"valence": null, "arousal": null},
  "effective": {"valence": null, "arousal": null}, "reward": null,
  "started_at": "...", "completed_at": null, "control": false
}
```
Indexes: **user_id + started_at**.

**preferences** `{user_id, affinity: {"0":0.5,...,"7":0.5}, bpm_pref, bpm_tol, track_penalty: {track_id: float}, step: int, recent_rewards: [..5]}` — **user_id** unique

**tracks** `{track_id, title, path, duration_s, bpm, features: [..], style_cluster, valence, arousal, source: "DEAM"}` — **track_id** unique

The `control` flag marks pilot interventions where a random track was played instead of AURA's pick (for the paired comparison).

## 15. Configuration (`backend/config.yaml`)

```yaml
labels: [neutral, happy, sad, angry, fear, disgust, surprise, calm]
va_prototypes: {neutral: [0,0], happy: [0.8,0.5], sad: [-0.7,-0.4], angry: [-0.6,0.8],
                fear: [-0.7,0.7], disgust: [-0.6,0.3], surprise: [0.2,0.8], calm: [0.6,-0.5]}
states:
  stress:  {v_max: -0.1, a_min: 0.2}
  calm:    {v_min: 0.1, a_min: -0.2, a_max: 0.2}
  focus:   {v_min: 0.1, a_min: 0.2}
  fatigue: {a_max: -0.2}
centroids: {stress: [-0.4,0.5], calm: [0.5,0.0], focus: [0.4,0.5], fatigue: [-0.2,-0.5]}
targets: {stress: calm, fatigue: focus, calm: maintain, focus: maintain}
confidence_gate: {default: 0.6, min: 0.5, max: 0.7}
reward: {alpha: 0.4, beta: 0.3, gamma: 0.3}
preference: {eta0: 0.2, decay: 0.95, affinity_init: 0.5, affinity_min: 0.05,
             penalty_step: 0.3, penalty_max: 0.8, cold_restart_n: 5, bpm_tol: 30}
recommend: {knn_k: 50, top_n: 5, recent_exclude: 5}
limits: {max_frames: 6, max_audio_s: 3, max_text_chars: 2000}
safety:
  persistent_negative: {days: 7, min_checkins: 8, frac_neg_v: 0.6, mean_v: -0.3, cooldown_days: 3}
  crisis_keywords_file: safety_keywords.txt
  resources: {GLOBAL: ["https://findahelpline.com"], IN: ["Tele-MANAS 14416 (verify before release)"]}
trend: {window_k: 5, hidden: 64, trigger_p: 0.6, cooldown_hours: 2}
```

## 16. Frontend technical notes

- **Capture:** `getUserMedia` for video and audio. Take a frame every ~700 ms for 3–5 s, draw to a 224×224 canvas, encode JPEG (quality 0.8). Record 3 s audio, resample to 16 kHz mono WAV in the browser (Web Audio API / Flutter plugin) before upload.
- **Permissions:** request only what the user consented to. Stop all tracks when a check-in ends. Show a visible recording indicator while capturing.
- **Visuals:** circumplex scatter with state regions shaded and the user's V-A point; timeline charts (`fl_chart`); modality confidence bars; before/after arrows on the plot after an intervention.
- **State:** keep a single "current intervention" object (pre event, track, target) in memory so the post check-in links correctly.
- **Offline/failure:** if the API is unreachable, show a clear error and do not silently drop data.
- **Language:** all copy non-clinical (see PRD §10).

## 17. Testing and evaluation

### 17.1 Unit tests (must exist)
- **Fusion:** weights sum to 1; single active modality gets weight 1; absent modality weight 0 and others renormalized; empty set raises `no_modalities`; equal confidences give equal weights.
- **State classification:** all vectors in §17.2.
- **Reward:** `r_explicit` mapping; ΔV_eff/ΔA_eff sign (Stress→Calm with A decreasing must give positive ΔA_eff); `R < 0` penalty application; cold restart after 5 negatives.
- **Recommender:** ranking changes when affinity changes; recently played tracks excluded; scores in [0, 1].
- **Safety:** crisis phrases trigger; ordinary text does not; persistent-negative rule on synthetic histories (positive and negative cases, cooldown).
- **Privacy:** after `DELETE /me`, no documents contain the user id; no field in any stored event contains raw bytes.

### 17.2 State classification test vectors

| V | A | state_conf | Expected |
|---|---|---|---|
| −0.30 | 0.50 | 0.80 | stress |
| 0.30 | 0.00 | 0.70 | calm |
| 0.30 | 0.50 | 0.70 | focus |
| 0.00 | −0.40 | 0.90 | fatigue |
| 0.00 | 0.50 | 0.90 | ambiguous (V within ±0.1) |
| −0.30 | 0.00 | 0.90 | ambiguous (negative V, neutral A) |
| 0.30 | 0.50 | 0.50 | ambiguous (confidence below gate) |
| −0.30 | 0.20 | 0.90 | ambiguous (A must be > 0.2 for stress) |
| 0.30 | −0.20 | 0.90 | calm (A ≥ −0.2 inclusive) |
| 0.30 | −0.21 | 0.90 | fatigue |

### 17.3 Offline model evaluation (paper §6.2)
- **Per modality and fused:** accuracy, macro precision, recall, F1 on the held-out split. Report per-class results and confusion matrices.
- **Baselines:** unimodal face, speech, text vs fused.
- **Ablation:** remove one modality at a time from the fused system.
- **Cross-dataset note:** acted datasets (RAVDESS) will overestimate real-world accuracy. Report cross-dataset results where possible and say so.
- **Music:** MAE/RMSE of the DEAM regressors; cosine-similarity alignment between target u and played tracks.
- **Trend (Stretch):** next-state accuracy; MAE/RMSE.

### 17.4 Pilot study (paper §6.2, scaled for 30 days)
- **Participants:** about 8–10 adults, with institutional/instructor approval and written informed consent. **[Decision]** The paper suggests larger studies as future work.
- **Design:** within-subject. Each participant does several check-ins where AURA picks the track and several where a random track is played (`control = true`), order randomized.
- **Measures:** raw ΔV and ΔA, effective shifts, star ratings, SUS questionnaire at the end.
- **Analysis:** paired tests (e.g. Wilcoxon signed-rank for small n) plus effect sizes. Report limitations honestly: small sample, short exposure, self-selected participants.
- **Data handling:** anonymized export only for participants with `research_use` consent.

### 17.5 Model cards and reports
`docs/MODEL_CARDS.md` per model: dataset, licence, label mapping, training config, metrics with confidence intervals if possible, calibration (ECE), known failure modes and demographic caveats.

## 18. DevOps

- `docker-compose.yml`: `api` (FastAPI), `mongo`, `web` (built frontend served statically). Environment from `.env` (not committed; provide `.env.example`).
- CI (GitHub Actions): lint (ruff), type-check (mypy, light), pytest on every push.
- Model artifacts: published as release assets or git-lfs. The API refuses to start if any required artifact or `calibration.json` is missing (clear error message).
- Seed script loads the DEAM catalog and features into MongoDB.
- Deployment target for the course: a single VM or local Docker demo. Enforce HTTPS if exposed publicly.

## 19. Decisions log: gaps and inconsistencies in the paper

| # | Paper issue | Decision in this spec |
|---|---|---|
| 1 | Table 2 trains speech on RAVDESS + IEMOCAP, but Table 5 lists only AffectNet, GoEmotions, DEAM and a custom set | Add RAVDESS and IEMOCAP to the dataset list (§4.2) |
| 2 | Recommendation described as cosine similarity (Eq. 4) in §3.4 but as k-Nearest Neighbours in Table 4 | kNN with cosine metric for retrieval, then re-rank (§9.4) |
| 3 | Embedding dimension per modality not defined for Eq. 1 | Use shared 8-class probability vectors (§4.1, §7) |
| 4 | Mapping `f` in Eq. 3 is "learned" but with no training data described | Initialize from class prototypes, optional fine-tune (§8.1) |
| 5 | Table 3 leaves gaps (e.g. V in [−0.1, 0.1] with high arousal) | Treat gaps as ambiguous (§8.2) |
| 6 | "Confidence in classification" for the 0.6 gate is undefined | `Σ w_i c_i` (§8.3) |
| 7 | Signed ΔA in the reward penalizes correct arousal reduction (Stress→Calm) | Use shifts toward the target, store raw deltas too (§10.2) |
| 8 | Eq. 5 gradient update without a differentiable policy | Simple weighted update for MVP, gradient variant is Stretch (§10.3) |
| 9 | DEAM regression direction (features→V-A) vs need for V-A→features | Train both directions (§9.3) |
| 10 | Behavioral model needs a dataset that does not exist | Stub in MVP, collect later (§5.4) |
| 11 | "Closed-loop biofeedback" in the paper's title/tables, but physiological sensing is out of scope | The loop uses measured affective shift and ratings only. Do not claim physiological biofeedback. |
| 12 | Reported results are absent (conceptual paper) | No targets are presented as results. All numbers here are plan targets. |

## 20. Work plan: 30 days, two people

**A** = ML, **B** = app and backend. Day 1 = Sat 2026-12-19.

| Days | Dates | Owner | Work | Output |
|---|---|---|---|---|
| D1–D3 | Dec 19–21 | A+B | Repo + CI skeleton; request AffectNet, IEMOCAP, DEAM; use open data meanwhile; API + DB contracts (§13, §14); wireframes; consent copy; ask instructor about pilot approval | **M1**: scope locked, data requested |
| D4–D9 | Dec 22–27 | A | Face model: preprocessing, training, calibration | `face` module + metrics |
| D4–D7 | Dec 22–25 | B | Text model: DistilBERT on GoEmotions with §4.3 mapping | `text` module + metrics |
| D4–D10 | Dec 22–28 | A | Speech model: MFCC pipeline, CNN-BiLSTM, calibration | `speech` module + metrics → **M2** |
| D7–D12 | Dec 25–30 | B | Music engine: DEAM features, regressors (§9.3), kNN index, style clusters, seed script | `recommender` + `tracks` seeded |
| D10–D13 | Dec 28–31 | A | Fusion, V-A map, state classifier, ambiguity gate, unit tests | `fusion`, `state` modules |
| D11–D17 | Dec 29–Jan 4 | B | Backend: FastAPI, MongoDB, auth/consent, `/checkin`, `/recommendations`, `/interventions`, feedback service | **M3**: pipeline works end to end |
| D14–D17 | Jan 1–4 | A | (Not on the board) Model-serving wrappers and integration tests with B | Models wired into the API |
| D13–D23 | Dec 31–Jan 10 | B | Frontend: all screens in §8, capture pipeline, charts, breathing prompt | **M4**: feature-complete |
| D15–D22 | Jan 2–9 | B | Consent flow, delete-my-data, safety service, crisis support screen | Safety + privacy acceptance tests pass |
| D18–D22 | Jan 5–9 | A | [Stretch] LSTM on SIMULATED sequences, proactive prompt | Only if MVP tests are green |
| D18–D28 | Jan 5–15 | A+B | Offline evaluation + ablation (A), pilot study (both; ~D24–D28) | Metrics tables, pilot data |
| D26–D30 | Jan 13–17 | A+B | Report, model cards, demo video, README, cleanup, buffer | **M5**: final delivery |

**Cut order if behind:** LSTM → behavioral stub extras → dashboard "what helps you" → breathing prompt polish → speech model to a pretrained feature extractor (decision to be agreed first, since it changes the paper's architecture).

## 21. Definition of done (MVP)

- [ ] `docker compose up` runs the full app locally.
- [ ] A new user can consent, check in with any subset of face, speech and text, see state and V-A, play a recommended track, rate it, and see the before/after shift.
- [ ] Preferences measurably change after feedback (shown in a test or demo).
- [ ] Dashboard shows real stored data.
- [ ] Every FR-01 to FR-14 acceptance criterion is met and tested.
- [ ] No raw media is persisted anywhere. Delete-my-data works.
- [ ] Safety rules (§12) tested with synthetic cases.
- [ ] Offline metrics, ablation and pilot results reported honestly, with limitations.
- [ ] `LICENSES.md`, model cards and README are written.

## Appendix: Paper equations at a glance

1. `E_fused = Σ w_i e_i`, `Σ w_i = 1`
2. `w_i = c_i / Σ_j c_j`, renormalized over active modalities
3. `(V, A) = f(E_fused) = (W_V E + b_V, W_A E + b_A)`
4. `sim(u, m) = (u · m) / (‖u‖ ‖m‖)`
5. `θ_{t+1} = θ_t + η ∇_θ R_t`, with `R_t = α r_explicit + β ΔV + γ ΔA` (defaults 0.4 / 0.3 / 0.3). This spec uses the effective shifts of §10.2.
6. `h_t = LSTM(s_{t−k:t−1}; θ)`, `ŝ_t = softmax(W_o h_t + b_o)`
