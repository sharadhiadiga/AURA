# AGENT RULES for the AURA project

These rules apply to every task. Read them, then read `docs/AURA_PRD_TRD.md`, before you write any code.

## Source of truth
1. `docs/AURA_PRD_TRD.md` is the source of truth. Build what it says. Do not add features that are not in it.
2. Items marked **[Decision]** in that file are the team's choices. Follow them. If you think one is wrong, stop and tell me instead of changing it.
3. Items marked **[Stretch]** are out of scope unless I say otherwise.
4. If something is unclear or two parts of the spec disagree, ask me. Do not guess silently.

## Code rules
5. Put every threshold, weight and hyperparameter in `backend/config.yaml`. No magic numbers in code.
6. Write unit tests together with each module. A task is done only when its tests pass.
7. Use Python 3.11, type hints, Pydantic v2 and async FastAPI. Format with ruff.
8. Keep modules small and behind the interfaces in TRD §5 (`ModalityResult`, `ModalityModel`).
9. Pure logic (fusion, state classification, reward) must be pure functions with no I/O, so tests are simple.
10. Do not install new heavy dependencies without telling me why. Pin versions in `requirements.txt`.

## Privacy and safety rules (never break these)
11. Never store raw camera frames or raw audio. Process in memory and discard. Store only derived outputs.
12. Do not store typed text unless the user opted in (`store_text`).
13. Never commit datasets, model weights over 50 MB, secrets, API keys or `.env` files. Keep `.env.example` instead.
14. UI and API text must be non-clinical. Never say "diagnosis", "depression" or "anxiety disorder".

## Honesty rules
15. Never invent results, accuracy numbers, datasets or user data.
16. Anything simulated must say `SIMULATED` in the code, the file name and any report.
17. When you run tests or scripts, show me the real output. Do not summarize failures as passes.
18. If you cannot do something (no GPU, no dataset, no network), say so plainly and stop.

## How to work
19. Start every task with a short plan. List the files you will create or change. Wait for my approval.
20. Make the smallest change that completes the task. Do not refactor unrelated files.
21. After finishing, run the tests, show the output, and list what you changed.
22. Stay inside the folders the task names. Model training scripts go in `ml/`. The API goes in `backend/`.
23. Do not move on to the next task by yourself.
