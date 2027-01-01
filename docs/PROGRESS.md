# AURA progress

Last updated: 2027-01-01 19:45 +05:30
Current part: Part 2: API, database, auth, consent, deletion
Status: done (42 tests passing against in-memory FakeDatabase; live MongoDB & Docker container verification pending)

## Completed parts
- Part 0: Repo skeleton, `.gitignore`, `.env.example`, `README.md`, `backend/requirements.txt`, `backend/config.yaml`, `backend/app/core/config.py`, `backend/tests/test_config.py` | tests: 7 passing | commit: `chore: scaffold AURA repo layout and validated config loader`
- Part 1: `backend/app/inference/base.py`, `backend/app/services/fusion.py`, `backend/app/services/state.py`, `backend/tests/test_fusion.py`, `backend/tests/test_state.py` | tests: 24 passing (31 total) | commit: `feat: implement pure fusion, V-A state classification, and target selection`
- Part 2: FastAPI app, schemas, Motor repositories/indexes, JWT auth, consent/settings/`DELETE /v1/me`, stub `POST /v1/checkin`, `Content-Length` pre-parse guard, `backend/Dockerfile`, `docker-compose.yml`, `backend/pyproject.toml`, `backend/tests/fake_db.py`, `backend/tests/test_api_part2.py` | tests: 11 passing against in-memory `FakeDatabase` (42 total) | commit: `feat: add FastAPI app, JWT auth, consent, deletion, and stub check-in`

## Blocked on human
- Live MongoDB integration and `docker compose up` container verification: Docker Desktop was experiencing an engine error (`npipe:////./pipe/dockerDesktopLinuxEngine` unavailable) and `mongod` is not installed locally. Once Docker Desktop is running, run `docker compose up --build` and verify `/health` and `/v1/*` against real MongoDB 7.

## Decisions changed or made (new [Decision]s go here, with the reason)
(none yet)

## Known issues / TODO
- Live MongoDB integration and Docker container startup (`docker compose up`) are pending verification; Part 2 API tests used an in-memory `FakeDatabase` and do not verify real MongoDB behavior.
- **Multi-collection deletion atomicity:** `AuraRepository.delete_all_user_data` runs sequential `delete_many` calls across the 6 user-scoped collections without a MongoDB multi-document transaction (single-node MongoDB in `docker-compose.yml` is not a replica set). Deleting `users` first blocks new authenticated requests, but an in-flight `POST /v1/checkin` that already passed auth could still race and write a late event/session. True atomicity requires a MongoDB replica set with `client.start_session()` transactions.
- **Chunked transfer without `Content-Length`:** `limit_checkin_body_size` middleware rejects `Content-Length > 2 MB` before Starlette's `MultiPartParser` runs, preventing disk spooling in `SpooledTemporaryFile(max_size=1MB)`. A chunked request omitting `Content-Length` could still reach the multipart parser.
- Remaining `backend/requirements.txt` packages (`numpy`, `mypy`, `types-pyyaml`) can be installed in small batches when needed.

## How to run
- Tests (in-memory fake DB): `cd backend && ..\.venv\Scripts\python.exe -m pytest -v`
- Lint: `cd backend && ..\.venv\Scripts\python.exe -m ruff check app tests`
- API (once Docker Desktop is running): `docker compose up --build`
- Frontend: (not yet implemented)

## Handoff note for the next agent
Part 2 final verification is complete: 42 tests pass, `ruff check` passes, `pip check` reports no broken requirements, and `FakeDatabase` is strictly confined to `backend/tests/fake_db.py`. Live MongoDB/Docker verification remains pending. Ready to plan and implement Part 3 (`services/safety.py`, `backend/safety_keywords.txt`, `services/feedback.py`, and their unit tests) upon user approval.
