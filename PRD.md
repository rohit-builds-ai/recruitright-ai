# Product Requirements Document — AI Recruitment Copilot

## 1. Product summary
A recruiter-assist workspace that turns a job brief and a set of resumes into structured candidate evidence, transparent requirement matching, tailored interview questions, and human-approved follow-up drafts.

## 2. Problem statement
Recruiters manually review large resume sets against role requirements, making it difficult to consistently extract evidence, compare candidates, and prepare structured interviews.

## 3. Target users and personas
- **Recruiter:** creates a role brief, reviews candidate evidence, prepares interviews, and decides next steps.
- **Recruitment coordinator:** manages resume uploads, parsing quality, and candidate records.
- **Hiring manager:** reviews evidence-backed summaries and interview questions; retains decision authority.

## 4. Primary user journey
1. Recruiter creates a role with must-have and nice-to-have criteria.
2. Recruiter uploads resumes (PDF/DOCX) with consent/authorization.
3. Parser extracts structured work history, skills, education, and project evidence.
4. Matching workflow maps role criteria to explicit resume evidence and missing information.
5. Recruiter reviews evidence, confidence/uncertainty, and parsing warnings.
6. Copilot generates role-specific interview questions.
7. Recruiter edits and approves an email draft; sending is disabled unless a human explicitly confirms.
8. Run history records tool events, results, approvals, and errors.

## 5. MVP scope
**Must have**
- Role/job brief creation and editing.
- Resume upload validation and parsing.
- Structured candidate profile with source references.
- Requirement-to-evidence matching with explainable criteria.
- Candidate comparison that avoids protected attributes.
- Interview question generation.
- Email draft generation with human approval; sending can remain a mocked integration in MVP.
- LangGraph workflow with typed tool schemas, step limits, timeouts, and trace view.
- Offline demo with clearly synthetic resumes and deterministic fixtures.
- Evaluation task set, baseline, tests, CI, Docker.

**Should have**
- CSV export with PII warnings and explicit confirmation.
- Integration adapter interfaces for ATS/email, not live write actions by default.
- Reviewer feedback and correction loop.

**Out of scope**
- Autonomous hiring/rejection/shortlisting decisions.
- Protected-attribute inference or scoring.
- Background checks, identity verification, compensation recommendations, or legal eligibility decisions.
- Unreviewed outbound messages or ATS writes.

## 6. Functional requirements
- FR-01: Validate file type, size, and parseability.
- FR-02: Extract structured fields with provenance to source page/section/text.
- FR-03: Flag missing, ambiguous, or low-confidence extraction.
- FR-04: Map each role criterion to supporting, contradicting, or missing evidence.
- FR-05: Show explanation and evidence; do not output a single opaque hiring score.
- FR-06: Generate interview questions linked to criteria and evidence gaps.
- FR-07: Provide editable follow-up drafts.
- FR-08: Require explicit human approval before any external side effect.
- FR-09: Keep an auditable run trace of tool names, inputs (redacted), outputs, and approvals.
- FR-10: Provide offline demo mode.

## 7. Non-functional requirements
- Strict privacy controls and short configurable retention.
- PII minimization and redaction in logs.
- Typed Pydantic schemas for tools and workflow state.
- Idempotent tools, bounded agent steps, timeouts, retries, and loop prevention.
- Accessible responsive UI and clear parsing/error states.

## 8. Success metrics
Primary: criterion-evidence mapping quality on a human-labeled evaluation set.
Secondary: extraction field-level precision/recall, evidence coverage, unsupported-claim rate, interview-question relevance, task completion rate, tool success rate, approval rate, steps/task, p50/p95 latency, cost/task.
No results should be claimed until measured.

## 9. Acceptance criteria
- Synthetic resumes and a synthetic role can run end-to-end without paid credentials.
- Every matched criterion links to actual extracted evidence or is marked missing.
- The UI clearly communicates uncertainty and parsing failures.
- No protected attributes appear in matching features or ranking logic.
- No email or external write occurs without a human approval step.
- Workflow has maximum step count, timeout, and graceful tool failure.
- `make test` and `make eval` run without paid credentials.
