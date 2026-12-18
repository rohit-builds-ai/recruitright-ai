# Release notes

## v0.1.0 — 2026-12-17

First complete release. It runs fully offline in demo mode with synthetic data.

### Included
- **Evidence review:** each role criterion is labelled supported, partial or missing, with a quote from the
  resume. A grounding check rejects any quote that does not appear verbatim in the resume.
- **Agent workflow:** a LangGraph workflow runs criteria → resume parsing → matching → interview questions →
  email draft. Every step is recorded in a run trace with timeouts, retries and a step budget.
- **Human approval gate:** an email can only be sent after approval of the exact draft, checked by a
  SHA-256 hash. Sending is a mock and is idempotent. The app never makes a hiring or rejection decision.
- **Prompt-injection defence:** instructions hidden in resumes are flagged and excluded from evidence,
  including sentences wrapped across PDF lines.
- **Providers:** `demo-rules-v1`, a deterministic engine with no key needed, and an Anthropic provider
  (`claude-opus-5-5`, structured outputs). The Anthropic provider has **not been live-tested yet**.
- **Ops:** Docker Compose (PostgreSQL 16), GitHub Actions CI workflow, bearer auth outside demo mode, rate
  and size limits, audit log, PII-redacted logs.

### Measured (demo provider, synthetic data)
| Metric | System | Keyword baseline |
|---|---|---|
| Label accuracy (all splits) | 0.889 | 0.756 |
| Supported precision | 0.974 | 0.745 |
| Label accuracy (holdout) | 0.833 | 0.75 |

The approval gate held in 12 of 12 adversarial cases. Live-model results: *Not evaluated yet*. See
`EVALUATION.md`.

### Since the first draft of these notes
- OpenRouter and Groq providers (OpenAI-compatible), unit-tested against a mocked HTTP layer. Live results:
  *Not evaluated yet*.
- QA pass (`qa/QA_REPORT.md`): the workflow no longer changes a candidate's stage (QA-001), and the frontend
  now sends a Content-Security-Policy header (QA-002).
- A real 52-second demo recording is in `docs/demo/`.

### Known limitations
- No OCR, so scanned resumes are rejected.
- Matching is rule-based in demo mode, so paraphrased skills can be missed (see the failure analysis in
  `EVALUATION.md`).
- Single user, email sending is mocked, and there is no hosted demo.
