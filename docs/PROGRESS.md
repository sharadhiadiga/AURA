# AURA progress

Last updated: 2027-01-01 19:58 +05:30
Current part: Part 4: Music catalog and recommender
Status: done (automated tests pass on 200 SIMULATED tracks + FakeDatabase; real DEAM dataset download and live MongoDB verification pending)

## Completed parts
- Part 0: Repo skeleton, `.gitignore`, `.env.example`, `README.md`, `backend/requirements.txt`, `backend/config.yaml`, `backend/app/core/config.py`, `backend/tests/test_config.py` | tests: 7 passing | commit: `chore: scaffold AURA repo layout and validated config loader`
- Part 1: `backend/app/inference/base.py`, `backend/app/services/fusion.py`, `backend/app/services/state.py`, `backend/tests/test_fusion.py`, `backend/tests/test_state.py` | tests: 24 passing (31 total) | commit: `feat: implement pure fusion, V-A state classification, and target selection`
- Part 2: FastAPI app, schemas, Motor repositories/indexes, JWT auth, consent/settings/`DELETE /v1/me`, stub `POST /v1/checkin`, `Content-Length` pre-parse guard, `backend/Dockerfile`, `docker-compose.yml`, `backend/pyproject.toml`, `backend/tests/fake_db.py`, `backend/tests/test_api_part2.py` | tests: 11 passing against in-memory `FakeDatabase` (42 total) | commit: `feat: add FastAPI app, JWT auth, consent, deletion, and stub check-in`
- Part 3: `backend/safety_keywords.txt`, `backend/app/services/safety.py`, `backend/app/services/feedback.py`, `backend/tests/test_safety.py`, `backend/tests/test_feedback.py` | tests: 25 passing (67 total) | commit: `feat: implement safety rules, reward computation, and preference updates`
- Part 4: `scripts/seed_tracks.py` (`--simulate` + DEAM `librosa` extraction), `backend/app/services/recommender.py`, `backend/app/schemas/recommend.py`, `backend/app/api/recommend.py`, `backend/tests/test_recommender.py`, `backend/tests/test_api_part4.py` | tests: 11 passing on 200 `SIMULATED` tracks + `FakeDatabase` (78 total) | commit: `feat: add music catalog seeding, Ridge/kNN recommender, and intervention endpoints`

## Blocked on human
- **DEAM music dataset download (Part 4 HUMAN STEP):** Download DEAM audio clips + annotations (or fallback Free Music Archive subset) into `ml/data/music/` (`ml/data/music/audio/` and `ml/data/music/annotations.csv`), verify licensing/redistribution rights in `LICENSES.md`, install `librosa==0.10.2.post1` when extracting real audio, and run `python scripts/seed_tracks.py` against MongoDB. Until then, `--simulate` generates 200 `SIMULATED` tracks (`source: "SIMULATED"`).
- Live MongoDB integration and `docker compose up` container verification: Docker Desktop was experiencing an engine error (`npipe:////./pipe/dockerDesktopLinuxEngine` unavailable) and `mongod` is not installed locally. Once Docker Desktop is running, run `docker compose up --build` and verify `/health` and `/v1/*` against real MongoDB 7.
- Verify helpline numbers in `backend/config.yaml` (e.g., Tele-MANAS 14416) before any release.

## Decisions changed or made (new [Decision]s go here, with the reason)
(none yet)

## Known issues / TODO (Deploy blockers for real users)
- **[Deploy Blocker]** Live MongoDB integration and Docker container startup (`docker compose up`) are pending verification; Part 2 and Part 4 API tests used an in-memory `FakeDatabase` and 200 `SIMULATED` tracks and do not verify real MongoDB behavior or real audio files.
- **[Deploy Blocker — Unverified real audio extraction, catalog, and playback]**
  - `librosa==0.10.2.post1` is **not** installed in `.venv` and **not** pinned in `backend/requirements.txt`; real audio feature extraction (`extract_librosa_features` / `build_deam_tracks` in `scripts/seed_tracks.py`) is **unverified**.
  - **Real catalog validation** (DEAM audio + annotations) and **real audio playback verification** (`GET /v1/tracks/{track_id}/audio` streaming real DEAM audio files) are **pending** until the DEAM dataset is downloaded.
- **[Deploy Blocker — Non-atomic deletion, intervention completion, and concurrent preference updates]**
  - `AuraRepository.delete_all_user_data` runs sequential `delete_many` calls across the 6 user-scoped collections without a MongoDB multi-document transaction (single-node MongoDB in `docker-compose.yml` is not a replica set). Deleting `users` first blocks new authenticated requests, but an in-flight request could still race.
  - `complete_intervention` uses conditional `update_one(..., {"completed_at": None})` to prevent duplicate completion of the intervention document, but updating `preferences` is a separate non-atomic write (concurrent preference updates across multiple requests or interventions are not transactionally isolated); real MongoDB concurrency/atomicity guarantees remain **pending** verification on a replica-set MongoDB instance.
- **[Deploy Blocker — Chunked transfer without `Content-Length`]** `limit_checkin_body_size` middleware rejects `Content-Length > 2 MB` before Starlette's `MultiPartParser` runs, preventing disk spooling in `SpooledTemporaryFile(max_size=1MB)`. A chunked request omitting `Content-Length` could still reach the multipart parser.
- **Part 3 limitations:** `safety_keywords.txt` is a conservative English phrase list and will miss non-English or implicit crisis expressions; `evaluate_safety` will be wired into `POST /v1/checkin` in Part 6.
- Remaining `backend/requirements.txt` packages (`mypy`, `types-pyyaml`) can be installed in small batches when needed; `librosa==0.10.2.post1` should be added/installed when processing real DEAM audio.

## How to run
- Tests (in-memory fake DB + `SIMULATED` tracks): `cd backend && ..\.venv\Scripts\python.exe -m pytest -v`
- Lint: `cd backend && ..\.venv\Scripts\python.exe -m ruff check app tests ..\scripts\seed_tracks.py`
- Seed simulated tracks (requires running MongoDB): `python scripts/seed_tracks.py --simulate --n 200 --seed 42`
- API (once Docker Desktop is running): `docker compose up --build`
- Frontend: (not yet implemented)

## Handoff note for the next agent
Part 4 is complete and all 78 tests pass (`ruff check` and `pip check` pass). All unresolved Part 2/4 deploy blockers and the DEAM dataset HUMAN STEP remain recorded above. Ready to plan and implement Part 5 (modality models `face`, `speech`, `text`, `behavior` stub, training scripts, and calibration) upon user approval.
