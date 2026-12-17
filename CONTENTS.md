# Repository contents

The application is implemented. Start with `README.md`. This file maps the repository.

| Path | What it is |
|---|---|
| `backend/` | FastAPI app, LangGraph workflow, rules engine, providers, Alembic migrations, tests, synthetic demo data |
| `frontend/` | Next.js app and Playwright E2E/accessibility tests |
| `qa/` | QA report, defect log, black-box probes, evidence logs |
| `evals/` | Versioned synthetic dataset, evaluation runner, latest results |
| `docs/` | Product brief, demo script, interview walkthrough, screenshots |
| `scripts/dev.py`, `Makefile` | Task runner (setup, dev, check, eval, e2e, security) |
| `docker-compose.yml` | PostgreSQL + backend + frontend |
| `.github/workflows/ci.yml` | CI: lint, types, tests, eval, E2E, security, Docker build |
| `AGENTS.md`, `PRD.md`, `RECRUITRIGHT-AI.md`, `QA_FRAMEWORK_FINAL.md` | Original build instructions and requirements |
| `ARCHITECTURE.md`, `DECISIONS.md`, `SECURITY.md`, `EVALUATION.md`, `TESTING.md`, `RUNBOOK.md`, `STATUS.md`, `ROADMAP.md`, `RELEASE_NOTES.md` | Engineering documentation |
| `DESIGN_SYSTEM.md`, `DESIGN_INSPIRATION.md` | Design principles and reference research |
