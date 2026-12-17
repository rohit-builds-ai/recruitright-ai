# Architecture

RecruitRight AI is a two-tier web app. A Next.js frontend talks only to a FastAPI backend. The backend owns
the data, runs the LangGraph analysis workflow, and calls an AI provider through one narrow interface.

## System

```mermaid
flowchart LR
  subgraph Browser
    UI["Next.js app<br/>TanStack Query, typed client"]
  end
  subgraph Frontend["Next.js server :3000"]
    RW["/api/* rewrite (proxy)"]
  end
  subgraph Backend["FastAPI :8000"]
    MW["Middleware: request size limit, request id,<br/>security headers, JSON logs with PII redaction"]
    AUTH["Bearer auth (outside demo), rate limits"]
    API["Routers: roles, candidates, runs,<br/>questions, drafts, system"]
    DOC["Document service: type/magic-byte checks,<br/>PDF/DOCX extraction, limits"]
    RUN["Run service (background task)"]
    G["LangGraph workflow + ToolRunner<br/>(timeouts, retries, step budget)"]
    P{{"Provider interface"}}
    DEMO["DemoProvider<br/>deterministic rules engine"]
    ANTH["AnthropicProvider<br/>structured outputs"]
    GR["Grounding verifier<br/>+ injection filter"]
    APR["Approval service<br/>content-hash gate, mock send"]
    AUD["Audit log"]
  end
  DB[("PostgreSQL / SQLite<br/>Alembic migrations")]
  FS[("Upload storage<br/>generated names")]
  CL(["Anthropic API<br/>(optional)"])

  UI --> RW --> MW --> AUTH --> API
  API --> DOC --> FS
  API --> RUN --> G --> P
  P --> DEMO
  P --> ANTH --> CL
  G --> GR
  API --> APR
  API & G & APR --> AUD
  API & G & APR & AUD --> DB
```

The browser never calls the backend directly. Next.js rewrites `/api/*` to `BACKEND_URL`, so the app is
same-origin and needs no CORS in normal use.

## Analysis workflow (one candidate)

```mermaid
stateDiagram-v2
  [*] --> ensure_criteria
  ensure_criteria --> parse_resume
  parse_resume --> match_candidate
  match_candidate --> generate_questions
  generate_questions --> draft_email
  draft_email --> finalize
  ensure_criteria --> finalize: halted
  parse_resume --> finalize: halted
  match_candidate --> finalize: halted
  generate_questions --> finalize: halted
  finalize --> [*]
  note right of draft_email
    Creates or updates a DRAFT only.
    There is no send tool.
  end note
```

- The graph is acyclic. Two independent guards stop runaway work: LangGraph's `recursion_limit` and the
  ToolRunner step budget (`AGENT_MAX_STEPS` plus one step per extra criterion).
- Each tool call runs with a timeout and with bounded retries (exponential backoff with jitter) for
  retryable provider errors. Every attempt is written as a `RunEvent` with summarised inputs and outputs,
  never resume text.
- A failure on one criterion is isolated: the other criteria are still assessed, and the run ends as
  `partial`. A fatal failure routes to `finalize`, which records `failed` or `partial`.
- Run status is `completed`, `partial` or `failed`. A run never sends email, changes a candidate's stage,
  or rejects anyone.

## Evidence grounding

Every claim must quote the resume. For each criterion the provider returns a status
(`supported | partial | contradicted | not_found`), a confidence, an explanation and quotes. The server then:

1. Locates each quote in the stored resume text, ignoring case and whitespace. Quotes that are not present
   are dropped and counted (`dropped_claims`).
2. Drops quotes that overlap lines flagged as prompt injection (`services/injection.py`).
3. Downgrades a `supported`, `partial` or `contradicted` claim that is left with no grounded quote to
   `not_found` with low confidence.
4. Stores character offsets, so the UI highlights the exact span in the resume.

The only summary shown to recruiters is a coverage count, for example "4 of 5 must-haves supported". It is
never a score and is never used to sort candidates. Lists are in upload order.

## Human approval gate

```mermaid
sequenceDiagram
  participant R as Recruiter
  participant UI
  participant API
  participant S as Approval service
  R->>UI: Review draft and save edits
  UI->>API: POST /drafts/{id}/approve {expected_hash}
  API->>S: hash(to, subject, body) == expected_hash ?
  S-->>API: approved_hash stored (or 409 stale_content)
  R->>UI: Send (confirm dialog)
  UI->>API: POST /drafts/{id}/send
  API->>S: status == approved AND current hash == approved_hash ?
  S-->>API: mock receipt (idempotent: a repeat send is a no-op)
```

Any edit to the subject, body or recipient changes the hash and revokes the approval. The email provider is
mock-only in this build.

## Modules

| Area | Path | Responsibility |
|---|---|---|
| API | `backend/app/api/` | HTTP contracts (`schemas.py`), auth, error model `{"error": {code, message}}` |
| Domain | `backend/app/domain.py` | Typed provider outputs. The profile has no protected-attribute fields |
| Documents | `backend/app/services/documents.py` | Validation, extraction, section splitting |
| Rules engine | `backend/app/services/rules.py`, `taxonomy.py` | Deterministic criteria extraction, profile parsing, assessment |
| Grounding | `backend/app/services/grounding.py`, `injection.py` | Quote verification and the injection filter |
| Agent | `backend/app/agent/` | Typed tools, ToolRunner, LangGraph graph |
| Providers | `backend/app/providers/` | `DemoProvider`, `AnthropicProvider`, prompt templates (`app/prompts/`) |
| Approvals | `backend/app/services/approvals.py` | Draft edit, approve, revoke, discard and mock send |
| Frontend | `frontend/src/` | Pages under `app/`, typed client `lib/api.ts`, contract mirror `lib/types.ts` |

## Data model

```mermaid
erDiagram
  ROLE ||--o{ CRITERION : has
  ROLE ||--o{ CANDIDATE : has
  CANDIDATE ||--|| RESUME_DOCUMENT : has
  CANDIDATE ||--o{ EVIDENCE_RESULT : has
  CRITERION ||--o{ EVIDENCE_RESULT : "assessed by"
  CANDIDATE ||--o{ INTERVIEW_QUESTION : has
  CANDIDATE ||--o{ EMAIL_DRAFT : has
  CANDIDATE ||--o{ RUN : has
  RUN ||--o{ RUN_EVENT : records
  AUDIT_EVENT }o--|| ROLE : "refers to (by id)"
```

Deleting a candidate cascades to the resume file, extracted text, evidence, questions, drafts and runs.
Audit events keep only identifiers and non-sensitive details; keys such as `text`, `body`, `email` and
`quote` are filtered out before writing.

## Providers

| | Demo (`LLM_PROVIDER=mock`, default) | Anthropic (`anthropic`) | OpenRouter / Groq (`openrouter`, `groq`) |
|---|---|---|---|
| Model | none (rules engine `demo-rules-v1`) | `ANTHROPIC_MODEL`, default `claude-opus-5-5` | `OPENROUTER_MODEL` / `GROQ_MODEL`, default `openai/gpt-oss-120b` |
| Output | deterministic | structured outputs parsed into the same Pydantic types | JSON mode, validated against the same Pydantic types, one repair retry |
| Grounding | same verifier | same verifier | same verifier |
| Cost | $0 | billed per token | billed per token (free tiers are rate-limited) |
| Status | tested (unit, integration, E2E, eval) | **Not evaluated yet** against the live API | unit-tested against a mocked HTTP layer; live results in `EVALUATION.md` once run |

All live providers share `StructuredLLMProvider` (`app/providers/structured.py`): the prompts, the
profile schema and the quote-grounding of extracted profiles live there, so each provider only implements
one `_parse` call. The OpenAI-compatible provider retries 429/5xx and network errors a bounded number of
times with exponential backoff and jitter, honouring `Retry-After` (capped at 60 s). It never retries auth
or bad-request errors.

The Anthropic provider uses the beta Messages `parse` API with typed output and server-side refusal
fallbacks. It maps auth, permission and bad-request errors to non-retryable errors, and treats refusals,
truncation and empty parses as errors. The resume is passed inside `<resume>` tags, and the system prompt
tells the model to treat it as untrusted data.

## Deployment

- Local: `uv` + `npm` (SQLite), or `docker compose up --build` (PostgreSQL 16, backend, frontend).
- Images: the backend runs as a non-root user with a `/api/ready` health check. The frontend uses Next.js
  `standalone` output and runs as a non-root user.
- Migrations: Alembic runs at startup when `AUTO_MIGRATE=true` (the default).
- No hosted deployment exists. No live demo URL is claimed.
