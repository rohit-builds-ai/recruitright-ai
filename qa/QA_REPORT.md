# QA report: RecruitRight AI

| | |
|---|---|
| Project | RecruitRight AI |
| Version / branch | v0.1.0 / `main` |
| Commit | `fa8b19a` (found at `0ed8fa6`; fixes in `fa8b19a`) |
| QA execution date | 2026-12-17 |
| Environment | Windows 11. Docker Compose stack: PostgreSQL 16, backend (Python 3.12) and frontend (Next.js 16 standalone, Node 24) on 127.0.0.1. Docker 28.3.2. Playwright with Chrome. |
| Reviewer | Claude (the same agent that built the product). **Not independent.** See below. |

> **Independence limitation.** `QA_FRAMEWORK_FINAL.md` requires independent verification. One agent ran this
> pass and also wrote the code and the tests. Each workstream was run one after another, as section 3 of
> the framework allows. The automated checks and black-box probes reduce this risk but do not remove it. A
> human, or a separate reviewer, should confirm the fixes and the recommendation.

## 1. Executive summary

The QA pass covered the recruiter journey, uploads, the approval gate, the agent workflow, the API
contracts, security headers and CORS, rate limits, privacy of logs and traces, accessibility, and the
demo-provider evaluation. It used the backend tests, the E2E suite, and 34 black-box probes run against the
Docker stack.

It found **2 defects**, both now fixed:
- **QA-001 (Medium):** the workflow changed the pipeline stage without a recruiter.
- **QA-002 (Low):** there was no CSP header.

No Critical or High defects were found. Live-model providers (Anthropic, OpenRouter, Groq) are **NOT
TESTED** against real APIs.

## 2. Release recommendation

**RELEASE RECOMMENDED** for the defined release target: a portfolio demo in demo mode
(`LLM_PROVIDER=mock`, synthetic data, mock email, local or Docker hosting).

- **Live-provider modes are outside this recommendation.** They have no live evaluation evidence; for them
  the status is INSUFFICIENT EVIDENCE.
- **The fixes need human sign-off.** Both fixes were retested by the agent that made them, so section 20
  needs the owner's approval.

## 3. Scope and exclusions

**In scope:**
- backend API and agent workflow
- frontend journeys
- Docker deployment on the local machine
- demo-provider AI evaluation
- security and privacy controls

**Excluded:**
- **Live LLM providers:** no API key was available.
- **Load and soak testing:** not run.
- **Manual screen-reader testing:** not run.
- **Hosted deployment:** none exists.
- **Real email sending:** not implemented by design.

## 4. Requirements traceability (main items)

| Requirement | Evidence | Status |
|---|---|---|
| FR: role and criteria extraction, must and nice separated, vague/proxy flagged | `test_extract_criteria_*`; probe P05; E2E journey | PASS |
| FR: resume upload validation (8.1) | `test_documents.py` (16 tests); probes P08–P15 | PASS |
| FR: evidence quotes verbatim from the resume | `test_verify_quotes_*`; API journey asserts span offsets; probe P17 | PASS |
| FR: prompt-injection text never cited | 5 backend tests; E2E injection test | PASS |
| FR-14: stage set by the recruiter only | probe P20; regression assertion | PASS after the QA-001 fix |
| FR: questions are editable | API journey (edit and delete) | PASS |
| 8.6: approval gate (blocked without approval, bound to the content hash, revoked on edit, idempotent send, audited) | 8 backend tests; probes P21–P27; E2E | PASS |
| No protected characteristics, no automatic decisions | probes P19, P20; schema review (`CandidateProfile`) | PASS |
| Offline demo mode | CI runs without secrets; the whole stack runs in demo mode | PASS |
| Live LLM providers | mocked-HTTP unit tests only | NOT TESTED (live) |

## 5. Environment and configuration

- **Settings:** `APP_ENV=demo`, `LLM_PROVIDER=mock`, `EMAIL_PROVIDER=mock`.
- **Database:** reset with `docker compose down -v` before the runs, then migrated by Alembic on startup.
- **Dataset:** synthetic resumes from `backend/demo_data`; evaluation dataset `evals/datasets/v1`
  (12 resumes, 90 labelled judgements).

## 6. Test execution summary

| Suite | Command | Result | Evidence |
|---|---|---|---|
| Lint, format, types, unit, integration and API tests, frontend build | `python scripts/dev.py check` | 102 passed, 92% coverage; ruff, mypy, ESLint and tsc clean | `qa/evidence/test-logs/check.log` |
| E2E, accessibility, CSP, mobile | `npx playwright test` against the Docker stack | 15 passed | `qa/evidence/test-logs/e2e.log` |
| Black-box API probes | `uv run python ../qa/probes/blackbox_probes.py --compose-logs` | 34 passed (31 passed and 3 failed in the first run, whose output was not saved; one failure was a probe mistake) | `qa/evidence/api/probes.json` |
| Security scans | `python scripts/dev.py security` | bandit 0 issues, pip-audit no known vulnerabilities, npm audit 0 | `qa/evidence/security/security.log` |
| Secret scan | gitleaks in CI, full history | pass (CI run 50015748129) | GitHub Actions |
| AI evaluation (demo provider) | `uv run python ../evals/run_eval.py` | see section 13 | `qa/evidence/ai-evaluation/eval.log` |

## 7. Functional and end-to-end results

- **PASS:**
  - the full journey (role → criteria → upload → analyse → evidence → approve → mock send)
  - editing an approved draft revokes the approval
  - injected text is flagged and never cited
  - unsupported files are rejected
  - form validation
  - mobile layout without horizontal overflow
- **Fixed:** QA-001, the automatic stage change.

## 8. API and integration results

- **Invalid input:** rejected with 422 (P03, P04, P07). Malformed JSON never causes a 500.
- **Unknown IDs:** return 404 (P06).
- **Duplicate uploads:** detected.
- **Path-traversal filenames:** reduced to the base name (P14b).
- **Agent run (P16):** completes. Re-running with the same input and configuration gives identical evidence
  (P17).

## 9. Database and data integrity

- **PASS:** a fresh PostgreSQL volume migrates on startup, and the app works end to end on it.
- **PARTIAL:** constraints, cascade deletes and the retention purge are covered by backend tests on SQLite.
  No separate audit of the PostgreSQL schema was done.

## 10. UI, responsiveness and accessibility

- **PASS:** axe-core finds no serious or critical WCAG 2.1 A/AA violations on 7 pages, and the phone layout
  passes.
- **PARTIAL:** keyboard use is exercised only indirectly, through role-based selectors.
- **NOT TESTED:** a manual screen-reader review.

## 11. Security and privacy

**PASS:**
- send without approval, a stale approval hash, send after edit, and a duplicate send are all blocked or
  have no effect (P21–P26)
- CORS rejects an unlisted origin (P29)
- the runs endpoint is rate limited (P30)
- run traces contain no resume text or email (P18)
- 217 lines of backend logs contain no candidate email or resume text (P31)
- the frontend source has no `dangerouslySetInnerHTML`
- a token is required outside demo mode (`test_token_required_outside_demo`,
  `test_non_demo_env_requires_token`)

**Fixed:** QA-002, the missing CSP.

**Residual risk:** see R4.

## 12. Performance and reliability

- **PASS (bounded scope):**
  - Retries, timeouts and the step budget are covered by unit tests.
  - Provider retries are covered by mocked-HTTP tests (429 with `Retry-After`, bounded 5xx retries, no
    retry on authentication errors).
  - Agent-run latency with the demo provider is p50 339 ms and p95 368 ms, measured in-process.
- **NOT TESTED:** load, concurrency and soak behaviour, and latency with a live model.

## 13. AI and agent evaluation results (demo provider, `demo-rules-v1`)

Measured on 12 synthetic resumes and 90 labelled judgements, from a single annotator. The full method is in
`EVALUATION.md`.

| Metric | System | Keyword baseline |
|---|---|---|
| Status accuracy (all splits) | 0.889 | 0.756 |
| Supported precision | 0.974 | 0.745 |
| Status accuracy (holdout) | 0.833 | 0.75 |

- Evidence hit rate: 0.915.
- JD criteria extraction precision and recall: 1.0 and 1.0. The demo rules were written against these job
  descriptions, so this is an optimistic number.
- Skills F1: 0.995.
- Agent task success: 1.0.
- Approval gate: held in 12 of 12 cases.

Live models: **Not evaluated yet.**

## 14. Defects by severity

| Severity | Open | Fixed |
|---|---|---|
| Critical | 0 | 0 |
| High | 0 | 0 |
| Medium | 0 | 1 (QA-001) |
| Low | 0 | 1 (QA-002) |

## 15. Fixes and retest results

Both fixes are in `fa8b19a`, and each has a regression test (details in `qa/BUG_REPORTS.md`). They were
retested by the same agent: the backend tests, the E2E suite and the probes all pass. **An independent
retest is still open.**

## 16. Untested areas and blockers

- **Live Anthropic, OpenRouter and Groq calls:** BLOCKED, because no API key is available.
- **Load testing:** NOT TESTED.
- **Manual screen-reader review:** NOT TESTED.
- **Hosted deployment:** NOT APPLICABLE, because no hosted target exists.
- **Multi-user access control:** NOT APPLICABLE; this is a single-user MVP.

## 17. Known limitations and residual risks

- **R1:** the demo rules engine misses paraphrased skills (see the failure analysis in `EVALUATION.md`).
- **R2:** the evaluation labels come from one annotator, so agreement between reviewers is unmeasured.
- **R3:** scanned or image-only resumes are rejected because there is no OCR.
- **R4:** the CSP allows `'unsafe-inline'` scripts. A nonce-based CSP would need fully dynamic rendering.
- **R5:** the QA was not independent (see above).

## 18. Evidence index

- `qa/evidence/test-logs/check.log`
- `qa/evidence/test-logs/e2e.log`
- `qa/evidence/api/probes.json`
- `qa/evidence/security/security.log`
- `qa/evidence/ai-evaluation/eval.log`
- `evals/results/latest.md`
- `qa/BUG_REPORTS.md`

## 19. Reproduction commands

```bash
docker compose down -v && docker compose up -d --build
python scripts/dev.py check && python scripts/dev.py security
cd frontend && npx playwright test && cd ..
cd backend && uv run python ../qa/probes/blackbox_probes.py --out ../qa/evidence/api/probes.json --compose-logs
uv run python ../evals/run_eval.py
```

## 20. Human approval

| Role | Name | Decision | Date |
|---|---|---|---|
| Project owner | | | |
