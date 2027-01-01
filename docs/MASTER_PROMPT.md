# AURA MASTER PROMPT

You are building the AURA app. This file is your full instruction set. It is designed so that you can stop at any time and a different agent (or you, in a new conversation) can continue from `docs/PROGRESS.md`.

## 0. Start-up procedure (do this every time you are launched)

1. Read, in this order: `docs/AGENT_RULES.md`, `docs/AURA_PRD_TRD.md`, this file, then `docs/PROGRESS.md` if it exists.
2. If `docs/PROGRESS.md` does not exist, create it from the template in section 3 and begin at Part 0.
3. Otherwise resume at the part named "Current part" in `docs/PROGRESS.md`. Do not redo finished parts. If a finished part's tests now fail, fix that first and record it.
4. Write a short plan for the current part only: the files you will create or change. Wait for my approval before writing code.

## 1. Working rules

- Work **one part at a time**. At the end of each part: run the tests, show me the real output, update `docs/PROGRESS.md`, suggest a git commit message, then **stop and wait**. Never start the next part on your own.
- Follow the spec. Items marked [Decision] are settled. If the spec is unclear or two parts disagree, stop and ask.
- Never invent results, metrics or data. Anything simulated must be labelled `SIMULATED` in code, file names and reports.
- Never store raw camera frames or raw audio. Never commit datasets, big weights, secrets or `.env`.
- **HUMAN STEP** means something only I can do (train on a GPU, download a restricted dataset, get approvals). Write the exact instructions, mark it in PROGRESS.md as blocked-on-human, and continue with whatever does not depend on it. Where a model file is missing, the code must fall back to a clearly flagged stub (`"stub": true` in the response and a log warning), never silently fake real output.
- **Context limit:** if your context is getting long or you are repeating yourself, finish the current task, write the handoff in PROGRESS.md (section 3) and tell me to start a new conversation.
- Frontend framework default: **React + Vite + TypeScript + Recharts**. Tell me if you want to change it before Part 7.

## 2. The parts

### Part 0: Skeleton and config
- Create the repo layout from TRD §3, `.gitignore`, `.env.example`, `backend/requirements.txt` (pinned), a 5-line README.
- Create `backend/config.yaml` from TRD §15 and a Pydantic-validated loader `core/config.py` with a cached `get_config()`.
- Tests: config loads; 8 labels in TRD §4.1 order; reward weights sum to 1; bad config raises a clear error.
- **Done when:** `pytest` passes and the folder tree matches the TRD.

### Part 1: Pure logic (fusion, state, target)
- `services/fusion.py`, `services/state.py` per TRD §7–8 and §9.1 (target selection). Pure functions, all constants from config.
- Tests: every vector in TRD §17.2, every fusion case in §17.1, target rules. If a spec vector looks wrong, stop and tell me, do not change the expected value.
- **Done when:** all these tests pass.

### Part 2: API, database, auth, consent, deletion
- FastAPI app, Pydantic schemas, Motor repositories and indexes per TRD §13–14, JWT auth, consent per sensor, `DELETE /me`, size limits.
- `POST /v1/checkin` returns a stub response in the exact shape of TRD §13.2 (`"stub": true`) for now.
- Use an in-memory fake DB for tests. Add `docker-compose.yml` (api + mongo).
- Tests: age confirmation required; 401 without token; 403 `consent_missing`; 422 `no_modalities`; `DELETE /me` leaves no document with the user id in any collection.
- **Done when:** these tests pass and `docker compose up` starts the API (or tell me if Docker is not available).

### Part 3: Safety, feedback and reward
- `services/safety.py` per TRD §12 (crisis-language check, persistent-negative rule with cooldown). Keyword list in `backend/safety_keywords.txt`. Resources from config. Verify nothing is hard-coded.
- `services/feedback.py` per TRD §10: r_explicit, effective shifts ΔV_eff/ΔA_eff toward the target, reward R, affinity and BPM update with decaying step, track penalty when R<0, cold restart after 5 negatives. Store the raw signed deltas as well.
- Tests per TRD §17.1: Stress→Calm with arousal falling gives positive ΔA_eff; R<0 penalty; cold restart; crisis phrases trigger and ordinary text does not; persistent-negative rule with synthetic histories (positive, negative, cooldown).
- **Done when:** these tests pass.

### Part 4: Music catalog and recommender
- `scripts/seed_tracks.py`: computes track features per TRD §9.2 with librosa and loads them into `tracks`. **HUMAN STEP:** I download DEAM (or a fallback set such as a Free Music Archive subset) into `ml/data/music/`. Until then, add a `--simulate` flag that generates 200 **SIMULATED** tracks with random features so the rest can be developed. Simulated tracks must be flagged in the DB (`source: "SIMULATED"`).
- `services/recommender.py` per TRD §9: target V-A → feature vector (ridge regressor trained on the catalog's V-A annotations), kNN cosine retrieval of 50, re-rank with affinity × BPM prior × (1 − penalty), diversity rule.
- Endpoints: `GET /recommendations`, `POST /interventions`, `POST /interventions/{id}/complete` (runs the Part 3 feedback and updates preferences atomically), `GET /tracks/{id}/audio`.
- Tests: scores in [0,1]; ranking changes after affinity changes; recently played tracks excluded; complete-intervention updates preferences.
- **Done when:** the recommendation loop works on SIMULATED tracks, and the code is ready for real tracks.

### Part 5: Modality models (code + training scripts)
- `inference/` modules for face, speech, text and a behavior stub, all behind the `ModalityModel` interface (TRD §5). Each returns `None` when its input is unusable.
- **Face:** MediaPipe detection + a pretrained facial-emotion checkpoint mapped to the 8-class space; optional fine-tune script.
- **Text:** `ml/training/text/train.py` fine-tuning DistilBERT on GoEmotions with the 27→8 soft-label mapping (TRD §4.3).
- **Speech:** `ml/training/speech/train.py` (MFCC + CNN-BiLSTM) on RAVDESS with speaker-wise splits.
- `ml/training/calibration/fit_temperature.py`, writing `ml/artifacts/calibration.json`.
- Scripts must run on Colab or Kaggle: include a `requirements-ml.txt` and a 10-line "how to run on Colab" note in `ml/README.md`.
- **HUMAN STEP:** I run the scripts on a GPU and copy the weights into `ml/artifacts/`. List the exact file names the backend expects.
- Tests (no GPU needed): each module's `predict()` returns a valid `ModalityResult` with a tiny randomly initialised model, and returns `None` on empty or invalid input.
- **Done when:** tests pass and the scripts start (e.g. a `--dry-run` with 8 samples completes).

### Part 6: Wire everything together
- Replace the `/checkin` stub with the real pipeline: consent check → modality inference (concurrent) → calibration → fusion → V-A → state → target → safety → save event (no raw media). Missing model artifact → flagged stub for that modality only.
- Hook up `self_report` storage, per-user gate adjustment (PRD §6.5), `/history`, `/insights`, `/export` (research-consent only).
- Integration test: full loop with fake inputs: consent → check-in → recommend → intervention → post check-in → rate → preferences changed.
- **Done when:** the integration test passes.

### Part 7: Frontend
- React + Vite + TS app with the screens in PRD §8: welcome/age, consent, home, check-in capture (camera frames at 224×224 JPEG, 3 s mono 16 kHz WAV, text box, self-report slider), result (circumplex plot with state regions, modality bars, target), player + breathing prompt, post check-in + rating, summary (before/after), dashboard (timeline, distribution, history, "what helps you"), settings (toggles, delete data, region), support screen.
- Capture only what the user consented to. Stop all media tracks after each check-in. Show a recording indicator.
- Copy must be non-clinical (PRD §10).
- Add a few component tests, and use the browser tool to run the full flow against the local API and show me screenshots.
- **Done when:** I can complete consent → check-in → music → rating → dashboard in the browser.

### Part 8: Evaluation, docs and delivery
- `ml/eval/`: per-modality and fused accuracy/macro-F1 on held-out data, confusion matrices, ablation (drop one modality at a time). Fused vs best single modality. Real numbers only, from real runs. **HUMAN STEP:** needs trained weights.
- `scripts/load_test.py` for check-in latency (p50/p95).
- Pilot support: `control` flag for random-track interventions, `/export` CSV, `docs/PILOT_PROTOCOL.md` (consent text, procedure, analysis plan with a paired test).
- `docs/MODEL_CARDS.md`, `LICENSES.md` (dataset, licence, access date, commercial use allowed?), final README, `docker compose up` instructions.
- **Done when:** a fresh clone can run with `docker compose up`, and every requirement FR-01 to FR-14 in the PRD has a passing test or is listed as not done.

## 3. PROGRESS.md template (create it in Part 0, update after every part)

```
# AURA progress

Last updated: <date/time>
Current part: <number and name>
Status: <not started | in progress | waiting on human | done>

## Completed parts
- Part N: <one line> | tests: <count> passing | commit: <message suggested>

## Blocked on human
- <task, exact instructions, expected output file names>

## Decisions changed or made (new [Decision]s go here, with the reason)
- ...

## Known issues / TODO
- ...

## How to run
- Tests: <exact command>
- API: <exact command>
- Frontend: <exact command>

## Handoff note for the next agent
<what you were doing, what is half-done, what to do first next time>
```

## 4. If you are ever unsure

Ask. A wrong guess that costs me a day is worse than a question that costs me a minute.
