# Build status

Last updated: 2026-12-17

## Completed (verified)

- **Product and design docs:** product brief, personas, journeys, acceptance criteria
  (`docs/PRODUCT_BRIEF.md`); design research with real findings (`DESIGN_INSPIRATION.md`); ADR-001 to
  ADR-013 (`DECISIONS.md`).
- **Backend:** FastAPI, SQLAlchemy and Alembic (SQLite or PostgreSQL). Resume validation and extraction
  (PDF, DOCX). Deterministic rules engine. Grounding verifier. Prompt-injection filter. LangGraph workflow with
  ToolRunner (timeouts, retries, step budget). Approval gate with mock send. Audit log. Bearer auth, rate
  limits, size limits, structured logs with PII redaction, retention purge. An Anthropic provider using
  structured outputs.
- **Frontend:** Next.js 16, Tailwind v4, shadcn/ui (Base UI) and TanStack Query. Dashboard; roles; criteria
  editor; upload; candidate review with evidence quotes highlighted in the resume; profile; interview
  questions editor; email approval flow; run trace; approvals queue; activity log; settings. Loading, empty
  and error states, keyboard navigation, and mobile layout.
- **Tests:** 91 backend tests (92% coverage) and 14 Playwright E2E, accessibility and mobile tests, all passing.
- **Evaluation:** versioned synthetic dataset, keyword baseline, dev and holdout splits, failure analysis
  (`EVALUATION.md`).
- **Ops:** Dockerfiles and `docker-compose.yml` (PostgreSQL 16). Built and run locally: all services healthy,
  and the E2E suite passes against the stack. `scripts/dev.py` and a `Makefile`. CI workflow written.
- **Security:** bandit, pip-audit and npm audit are clean (`SECURITY.md`).

## In progress

- None.

## Not done / blocked on the owner

| Item | Why | Next step |
|---|---|---|
| Live Anthropic evaluation | Needs an API key (the owner will add it to `.env`) | Set `LLM_PROVIDER=anthropic` and `ANTHROPIC_API_KEY`, then run `cd backend && uv run python ../evals/run_eval.py --provider anthropic` and record the results in `EVALUATION.md` |
| CI run on GitHub | The repository has not been pushed | Push, check that the workflow passes, then add a badge |
| Hosted demo | Not deployed; no URL claimed | Optional: deploy the Docker images |
| Demo video / GIF | Needs a screen recording | Follow `docs/DEMO_SCRIPT.md` |
| Independent QA review | Same author wrote the code and tests | See `QA_FRAMEWORK_FINAL.md` |

## Not implemented (out of MVP scope)

Real email sending, multi-user accounts and SSO, OCR for scanned resumes, semantic (embedding) retrieval,
ATS integrations, candidate comparison view, and analytics beyond the dashboard.
