# AURA progress

Last updated: 2027-01-02 00:55 +05:30
Current part: Part 7: Frontend
Status: done (all 11 PRD screens, live camera preview fix, media capture/cleanup, safety overrides, dev-only mock mode, Vitest suite [18/18], TypeScript/ESLint/Vite build, backend 93-test regression, and manual browser verification in mock mode passed; mobile layout polish deferred)

## Completed parts
- Part 0: Repo skeleton, `.gitignore`, `.env.example`, `README.md`, `backend/requirements.txt`, `backend/config.yaml`, `backend/app/core/config.py`, `backend/tests/test_config.py` | tests: 7 passing | commit: `chore: scaffold AURA repo layout and validated config loader`
- Part 1: `backend/app/inference/base.py`, `backend/app/services/fusion.py`, `backend/app/services/state.py`, `backend/tests/test_fusion.py`, `backend/tests/test_state.py` | tests: 24 passing (31 total) | commit: `feat: implement pure fusion, V-A state classification, and target selection`
- Part 2: FastAPI app, schemas, Motor repositories/indexes, JWT auth, consent/settings/`DELETE /v1/me`, stub `POST /v1/checkin`, `Content-Length` pre-parse guard, `backend/Dockerfile`, `docker-compose.yml`, `backend/pyproject.toml`, `backend/tests/fake_db.py`, `backend/tests/test_api_part2.py` | tests: 11 passing against in-memory `FakeDatabase` (42 total) | commit: `feat: add FastAPI app, JWT auth, consent, deletion, and stub check-in`
- Part 3: `backend/safety_keywords.txt`, `backend/app/services/safety.py`, `backend/app/services/feedback.py`, `backend/tests/test_safety.py`, `backend/tests/test_feedback.py` | tests: 25 passing (67 total) | commit: `feat: implement safety rules, reward computation, and preference updates`
- Part 4: `scripts/seed_tracks.py` (`--simulate` + DEAM `librosa` extraction), `backend/app/services/recommender.py`, `backend/app/schemas/recommend.py`, `backend/app/api/recommend.py`, `backend/tests/test_recommender.py`, `backend/tests/test_api_part4.py` | tests: 11 passing on 200 `SIMULATED` tracks + `FakeDatabase` (78 total) | commit: `feat: add music catalog seeding, Ridge/kNN recommender, and intervention endpoints`
- Part 5: Shared `preprocessing.py`, `calibration.py`, `models_nn.py`, wrappers (`face.py`, `speech.py`, `text.py`, `behavior.py`), `ml/requirements-ml.txt`, `ml/README.md`, `ml/training/{common.py,face/train.py,speech/train.py,text/train.py,calibration/fit_temperature.py}`, `backend/tests/test_inference_part5.py` | tests: 6 lightweight tests passing (84 total) | commit: `feat: add modality inference wrappers, shared preprocessing, and Colab training scripts`
- Part 6: `backend/app/inference/registry.py`, `backend/app/api/multipart_guard.py`, `backend/app/services/calibration.py`, `backend/app/services/insights.py`, `backend/app/api/history.py`, `backend/app/schemas/history.py`, integrated `POST /v1/checkin`, startup artifact enforcement, simulated/crisis-fallback isolation, intervention validation, and `backend/tests/test_part6_integration.py` | tests: 9 integration tests passing (93 total) | commit: `feat: wire end-to-end check-in pipeline, safety, calibration, history, insights, and export`
- - - Part 7: React + Vite + TypeScript + Recharts frontend in `frontend/` (all 11 PRD screens, `sessionStorage`-scoped session state, in-memory camera 224x224 JPEG & 16 kHz mono WAV capture with persistent `<video>` preview & strict track teardown, custom SVG `CircumplexPlot`, Recharts dashboard, crisis-language override blocking music, `SIMULATED` unavailable-audio handling + separate reflection/4-4-4-4 breathing timer, dev-only mock API mode, and Vitest/RTL test suite) | tests: 18 frontend tests passing + 93 backend tests passing | commit: pending user review

## Blocked on human
- **Modality model training (Part 5 HUMAN STEP):** Local laptop (`E:\aura`) has 7.75 GB RAM (~0.83 GB free) and an NVIDIA GeForce MX350 (2 GB VRAM), which is insufficient for AffectNet/GoEmotions/RAVDESS training. Follow `ml/README.md` to train on Google Colab/Kaggle GPU and copy these artifacts into `ml/artifacts/`:
  - `ml/artifacts/face_resnet50.pt`
  - `ml/artifacts/speech_cnn_bilstm.pt`
  - `ml/artifacts/text_distilbert/`
  - `ml/artifacts/calibration.json`
- **DEAM music dataset download (Part 4 HUMAN STEP):** Download DEAM audio clips + annotations (or fallback Free Music Archive subset) into `ml/data/music/`, verify licensing/redistribution rights in `LICENSES.md`, install `librosa==0.10.2.post1` when extracting real audio, and run `python scripts/seed_tracks.py` against MongoDB.
- **Live MongoDB integration & `docker compose up`:** Docker is not installed on the current laptop and `mongod` is not running locally. Once Docker/MongoDB is available, run `docker compose up --build` and verify `/health` and `/v1/*` against real MongoDB 7.
- Verify helpline numbers in `backend/config.yaml` (e.g., Tele-MANAS 14416) before any release.

## Decisions changed or made (new [Decision]s go here, with the reason)
- Missing-weight behavior: `FaceModel`, `SpeechModel`, and `TextModel` default to `allow_stub=False` (raise `ModelUnavailableError` on `load()` and return `None` on `predict()` with a warning log). `AURA_ALLOW_STUB_INFERENCE` defaults to `false` so production startup refuses to start when artifacts are missing (TRD §18). Synthetic flagged dev stubs (`stub: true`) are only emitted when explicitly enabled (`AURA_ALLOW_STUB_INFERENCE=true` or `allow_stub=True` in test fixtures).
- Simulated-data isolation: Simulated check-in events (`stub=True`), crisis fallback events (`crisis_fallback=True`), and `SIMULATED` track interventions (`simulated=True`) are excluded from genuine user preferences (written to an isolated `preferences.simulated` bucket), per-user gate calibration, persistent-negative checks, `GET /v1/insights` genuine statistics/top clusters, and `GET /v1/export`.
- Zero-disk multipart parsing: `POST /v1/checkin` parses multipart/urlencoded bodies in memory via `python_multipart.MultipartParser` + `CheckinBodySizeMiddleware` instead of Starlette's `SpooledTemporaryFile` parser, enforcing the 2 MB streaming limit (with or without `Content-Length`) and 200 KB per-part limits before full buffering.
- Part 7 frontend architecture: React + Vite + TypeScript + Recharts with midnight-purple/lavender + teal theme, Vite `/v1` + `/health` dev proxy (production CORS deferred to Part 8), `sessionStorage` (`aura.session.v1`) for pseudonymous JWT/consents/settings (never raw media or check-in text), explicit `SIMULATED TRACK — AUDIO UNAVAILABLE` handling with separate optional reflection/breathing timer, and dev-only mock mode (`npm run dev:mock`) gated by `import.meta.env.DEV`.

## Known issues / TODO (Deploy blockers for real users)
- **[Deploy Blocker]** Live MongoDB integration and Docker container startup (`docker compose up`) are pending verification; Part 2, Part 4, and Part 6 API tests used an in-memory `FakeDatabase` and synthetic/mock `ModalityModel`s / `SIMULATED` tracks.
- **[Deploy Blocker — Unverified ML execution paths]** `torch`, `torchvision`, `transformers`, `mediapipe`, `opencv-python`, and `librosa` are **not** installed in `E:\aura\.venv`. Neural-network forward passes, `face/train.py`, `speech/train.py`, and `text/train.py` (including their `--dry-run` modes) are **unverified** locally and must be executed on Colab/Kaggle GPU.
- **[Deploy Blocker — Unverified real audio extraction, catalog, and playback]** `librosa==0.10.2.post1` is not installed/pinned in `backend/requirements.txt`; real DEAM extraction, catalog validation, and audio streaming (including frontend `<audio>` playback against real DEAM files) remain pending.
- **[Deploy Blocker — Non-atomic deletion, intervention completion, and concurrent preference updates]** Sequential `delete_many` calls and separate `complete_intervention` + `update_preferences` writes lack MongoDB multi-document transaction isolation (single-node MongoDB is not a replica set).
- **Production CORS / static serving:** Frontend dev uses Vite proxy (`/v1`, `/health` -> `127.0.0.1:8000`); production nginx/CORS setup is deferred to Part 8.
- **Mobile responsiveness polish (Part 7 follow-up):** Manual browser verification confirmed all 11 screens render, the complete simulated user journey and box breathing timer work, and the live camera preview works (black preview resolved); mobile viewport layout/spacing refinements are deferred to the final frontend polishing phase.
- **Browser screenshot capture:** Automated screenshot capture was not available in the agent environment; manual browser verification in mock mode confirmed the above flows.
- **Research export caveat:** `GET /v1/export` removes `user_id`, `session_id`, `event_id`, `intervention_id`, `text_stored`, and raw media and coarsens timestamps to UTC hours, but cohort-level quasi-identifier re-identification has not yet been formally audited.
- **Part 3 limitations:** `safety_keywords.txt` is a conservative English phrase list; crisis detection now runs in `POST /v1/checkin` independently of model availability.

## How to run
- Backend tests (lightweight, no GPU/MongoDB needed): `cd backend && ..\.venv\Scripts\python.exe -m pytest -v`
- Backend lint: `cd backend && ..\.venv\Scripts\python.exe -m ruff check app tests ..\scripts\seed_tracks.py ..\ml\training`
- Frontend install: `cd frontend && npm install --no-audit --no-fund`
- Frontend dev (mock mode, no backend/MongoDB/ML needed): `cd frontend && npm run dev:mock`
- Frontend dev (real FastAPI backend via Vite proxy): `cd frontend && npm run dev`
- Frontend checks: `cd frontend && npm run typecheck && npm run lint && npm test && npm run build`
- Calibration dry-run: `.\.venv\Scripts\python.exe ml\training\calibration\fit_temperature.py --dry-run`
- Cloud GPU training: see `ml/README.md`

## Handoff note for the next agent
Part 7 is complete (18/18 frontend tests, `tsc`, `eslint`, `vite build`, manual browser verification in mock mode including live camera preview, and all 93 backend tests + `ruff` + `pip check` passing). Mobile layout polish is noted as pending above. Ready to begin Part 8 or final frontend polish upon user approval.
