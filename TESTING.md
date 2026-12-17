# Testing

Every command below was run on 2026-12-17 (Windows 11, Python 3.12, Node 24) with the results shown. Tests
never need paid credentials: the model layer uses the deterministic demo provider, or fakes for the
Anthropic path.

## Commands

| Layer | Command | Result (2026-12-17) |
|---|---|---|
| Lint + format (Python) | `cd backend && uv run ruff check app tests ../evals ../scripts && uv run ruff format --check app tests ../evals ../scripts` | pass |
| Type check (Python) | `cd backend && uv run mypy app` | no issues, 37 files |
| Unit + integration + API | `cd backend && uv run pytest -q --cov=app` | **102 passed**, coverage 92% |
| Lint + types (frontend) | `cd frontend && npm run lint && npm run typecheck` | pass |
| Production build | `cd frontend && npm run build` | pass |
| Evaluation suite | `cd backend && uv run python ../evals/run_eval.py` | see [EVALUATION.md](EVALUATION.md) |
| E2E + accessibility + mobile | `cd frontend && npx playwright test` (stack running) | **15 passed** against the Docker stack (PostgreSQL) at `fa8b19a`; log in `qa/evidence/test-logs/e2e.log` |
| Security | `python scripts/dev.py security` | bandit 0 issues, pip-audit clean, npm audit 0 |
| Docker | `docker compose build && docker compose up -d` | images built; all three services healthy |

One-liners: `python scripts/dev.py check | eval | e2e | security` (or `make check` and so on on macOS/Linux).

## What the tests cover

**Backend (`backend/tests/`, 91 tests)**
- *Documents (16):* PDF and DOCX extraction; rejection of wrong types, spoofed extensions, oversize files,
  too many pages, encrypted PDFs, image-only scans, DOCX zip bombs; safe filenames.
- *Rules and grounding (25):* criteria extraction (must/nice, no headings, proxy flags), years with
  overlapping roles, negation leading to `contradicted`, "learning" leading to `partial`, skills-only leading to
  `partial`, quote location, paraphrase rejection, prompt injection (single line, wrapped lines, through a real
  PDF), and the name-swap fairness check.
- *Agent (15):* retries, non-retryable errors, timeout, step budget, fatal-failure routing, isolated
  per-criterion failure, crash containment, idempotent re-runs, never overwriting an approved draft,
  re-parsing on re-run, no send node in the graph, tool schemas reject unknown fields.
- *API (17):* full recruiter journey, upload results per file, filters without ranking, manual stage changes,
  error format, payload too large, health/ready/version, demo seed idempotency.
- *Approvals and security (18):* send blocked without approval, approval bound to content, edit or recipient
  change revokes it, duplicate send is a no-op, sent drafts are locked, auth outside demo, startup config
  validation, rate limit, purge and delete, audit without PII, log redaction, security headers.

**Frontend (`frontend/e2e/`, 15 tests, Playwright + axe-core)**
- Recruiter journey: create role, extract criteria (proxy flag visible), upload PDF, analyse, click a quote
  (span highlighted), approve, confirm mock send (receipt shown), run trace.
- Editing an approved draft revokes approval and hides Send.
- Prompt injection in an uploaded PDF is shown but never cited, and the profile shows a warning.
- An unsupported file is rejected per file with a message; form validation states.
- axe WCAG 2.1 A/AA scan with **no serious or critical violations** on 7 pages; keyboard skip link and
  navigation.
- Core pages load with the Content-Security-Policy header and no CSP violations (QA-002).
- Mobile (Pixel 7 profile): no horizontal overflow on 5 core screens; the navigation sheet opens.

**Black-box probes (`qa/probes/blackbox_probes.py`, 34 checks)** run against a live stack: upload edge
cases, the approval gate, CORS, rate limits, and leaks of personal data in traces and logs. Results:
`qa/evidence/api/probes.json`; report: `qa/QA_REPORT.md`.

Running E2E locally with an installed Chrome instead of a Playwright download: `PW_CHANNEL=chrome npx playwright test`.

## Bugs found by testing (and fixed)

| Found by | Bug | Fix |
|---|---|---|
| Browser test (screenshots) | Injected sentence wrapped across PDF lines; the continuation was cited as evidence | Flag continuation lines until the sentence ends, plus regression tests through real PDF extraction |
| Browser test | Re-analysis reused a stale parsed profile | Each run re-parses (`test_rerun_refreshes_profile`) |
| axe | Neutral badge contrast 4.34:1 (< 4.5:1); invalid `<dl>` structure on the dashboard | Darker `--muted-foreground`; restructured stat cards |
| Browser console | Hydration mismatch (`<div>` inside `<p>`; data resolving before a later boundary hydrated) | Semantic fix; data views render after hydration (`ClientGate`) |
| Unit test | `.env.example` blanks (`API_TOKEN=`) would have switched on auth in demo mode; `DATABASE_URL=` became `''` | `env_ignore_empty=True` (`test_blank_env_values_mean_unset`) |

## Not covered / limits

- The **live Anthropic provider** is not exercised by tests (no paid calls in CI). Its error mapping is unit-tested with fakes.
- **CI has not run yet.** `.github/workflows/ci.yml` exists but the repository has not been pushed.
- **No load or performance testing** beyond the evaluation's in-process latency.
- **QA independence is limited.** The same author (AI-assisted) wrote the code, tests and evaluation labels.
  An independent review (see `QA_FRAMEWORK_FINAL.md`) has not been done.
- Automated accessibility checks find only part of the issues. No manual screen-reader pass has been done.
