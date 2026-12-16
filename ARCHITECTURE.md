# Architecture — AI Recruitment Copilot

```mermaid
flowchart TD
  A[Recruiter UI] --> B[FastAPI]
  B --> C[Role and Resume Services]
  C --> D[Resume Parser]
  D --> E[(Neon PostgreSQL)]
  B --> F[LangGraph Orchestrator]
  F --> G[Typed Tools]
  G --> H[Candidate Evidence Retrieval]
  H --> E
  G --> I[Criteria-to-Evidence Matcher]
  I --> J[Interview Question Generator]
  J --> K[Human Review and Approval]
  K --> L[Email Draft / Mock Sender]
  F --> M[Run Trace and Audit Log]
```

## Proposed stack
- Frontend: Next.js + TypeScript + Tailwind CSS.
- Backend: Python + FastAPI + Pydantic.
- Agent orchestration: LangGraph with explicit typed state and bounded transitions.
- Database: Neon PostgreSQL for roles, candidate records, extraction results, run traces, and approvals.
- File storage: local development storage adapter; production object storage selected only after evaluating current terms/security.
- Parsing: modular PDF/DOCX adapters with fixture-based tests.
- Model layer: provider abstraction; deterministic mock mode by default for local demo.

## Agent design
Tools should be narrow and typed:
- `parse_resume(resume_id)`
- `extract_role_criteria(role_id)`
- `search_candidates(role_id, filters)`
- `get_candidate_profile(candidate_id)`
- `match_candidate(role_id, candidate_id)`
- `generate_interview_questions(role_id, candidate_id)`
- `draft_followup_email(candidate_id, context)`
- `send_email(draft_id)` — disabled/mock-only unless explicitly approved by a human.

The UI may show tool-call names, status, redacted inputs, outputs, and evidence. Never expose private chain-of-thought.
