# AURA progress

Last updated: 2027-01-01 19:03 +05:30
Current part: Part 0: Skeleton and config
Status: done

## Completed parts
- Part 0: Repo skeleton, `.gitignore`, `.env.example`, `README.md`, `backend/requirements.txt`, `backend/config.yaml`, `backend/app/core/config.py`, `backend/tests/test_config.py` | tests: 7 passing | commit: `chore: scaffold AURA repo layout and validated config loader`

## Blocked on human
(none yet)

## Decisions changed or made (new [Decision]s go here, with the reason)
(none yet)

## Known issues / TODO
- Installing all of `backend/requirements.txt` in a single `pip install` call hit a `MemoryError` in `pip`'s resolver in this environment; Part 0 packages (`pydantic`, `pyyaml`, `pytest`, `ruff`) were installed into `.venv` directly. Remaining packages (`fastapi`, `motor`, `pyjwt`, etc.) can be installed in smaller batches in Part 2.

## How to run
- Tests: `cd backend && ..\.venv\Scripts\python.exe -m pytest -v`
- Lint: `cd backend && ..\.venv\Scripts\python.exe -m ruff check app tests`
- API: (not yet implemented)
- Frontend: (not yet implemented)

## Handoff note for the next agent
Part 0 is complete and all 7 config tests pass (`ruff check` also passes). Ready to plan and implement Part 1 (`services/fusion.py`, `services/state.py`, and their unit tests) upon user approval.
