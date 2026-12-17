# Product Brief — RecruitRight AI

Status: Phase 0 (discovery) output. Sources: `PRD.md`, the master execution prompt, and `AGENTS.md`. Where these disagree, see `DECISIONS.md`.

## 1. Problem statement
A recruiter hiring for one role may receive hundreds of resumes. For each one they must read the resume, find evidence for every requirement in the job description, notice what is missing, prepare interview questions and write follow-ups. Doing this by hand is slow. Two recruiters reading the same resume often reach different conclusions. The reasoning behind a shortlist is rarely written down.

RecruitRight AI turns a job description and a set of resumes into **criterion-level evidence**: for each requirement, it shows the resume text that supports it, contradicts it, or shows that it is missing. It then prepares interview questions and follow-up drafts. **A human makes every decision.**

## 2. Personas
| Persona | Goal | Pain today | What they need from RecruitRight |
|---|---|---|---|
| **Recruiter** (primary) | Build a well-evidenced shortlist quickly | Re-reads resumes; inconsistent notes | Requirement-by-requirement evidence with quotes, gaps, and ready interview questions |
| **Recruitment coordinator** | Get resumes into the system cleanly | Bad files, unreadable PDFs, missing fields | Clear upload validation, parse status, and extraction warnings they can fix |
| **Hiring manager** | Prepare for interviews and judge fit | Gets a forwarded PDF and a one-line opinion | Evidence summary and questions linked to the criteria they care about |

## 3. Primary user journey (the MVP vertical slice)
1. Recruiter creates a **role** by pasting a job description.
2. The system **extracts criteria** (must-have and nice-to-have). The recruiter edits and confirms them.
3. Recruiter **uploads resumes** (PDF/DOCX). Each file is validated, then parsed into a structured profile. Every field links to the exact resume text it came from.
4. Recruiter starts an **analysis run**. A LangGraph workflow parses, matches, and generates interview questions and a follow-up draft. Every step is recorded in a run trace.
5. Recruiter reviews the **evidence matrix**. Each criterion is marked *Supported*, *Partial*, *Contradicted* or *Not found*, with the quote and an explanation.
6. Recruiter reviews and edits **interview questions**. Each question is linked to a criterion or a gap.
7. Recruiter edits the **follow-up email draft** and explicitly **approves** it. Only then can the (mock) sender run. The approval is bound to the exact content.
8. **Activity history** shows runs, tool calls, approvals and errors.

## 4. Functional requirements
| ID | Requirement | MVP |
|---|---|---|
| FR-01 | Create, edit, list and delete roles | Must |
| FR-02 | Extract structured criteria from a job description; the recruiter can edit, add and remove them and mark each must-have or nice-to-have | Must |
| FR-03 | Upload PDF/DOCX resumes; validate extension, MIME/magic bytes, size and text content | Must |
| FR-04 | Parse resumes into a typed profile (skills, experience, education, projects, certifications), with source spans | Must |
| FR-05 | Flag missing, ambiguous or low-confidence fields; a missing field is never treated as a negative fact | Must |
| FR-06 | For each criterion: label supporting, contradicting or missing evidence, with quotes and an explanation | Must |
| FR-07 | Show a transparent coverage summary (e.g. "3 of 4 must-haves supported") instead of an opaque score | Must |
| FR-08 | Generate interview questions linked to criteria and evidence gaps; the recruiter can edit and delete them | Must |
| FR-09 | Generate an editable follow-up draft; sending requires explicit, content-bound approval; mock sender only | Must |
| FR-10 | Record an auditable run trace: tool name, status, duration, redacted input/output summary, errors and approvals | Must |
| FR-11 | Offline demo mode with synthetic fixtures and a deterministic provider | Must |
| FR-12 | Delete a candidate and all derived data | Must |
| FR-13 | Recruiter dashboard: active roles, candidates, pending approvals, recent runs | Must |
| FR-14 | Candidate stage tracking (New → Reviewing → Interview → Closed), set manually by the recruiter only | Should |
| FR-15 | Real LLM provider (Anthropic Claude) behind the provider interface | Should |
| FR-16 | CSV export with PII warning | Could (Planned) |
| FR-17 | Semantic (embedding) evidence retrieval | Could (Planned, see ADR-007) |

## 5. Non-functional requirements
- **Safety:** no protected-attribute inference, no automatic rejection or ranking for decisions, and no external action without approval.
- **Grounding:** every evidence quote must appear verbatim in the stored resume text. If it doesn't, it is dropped and counted as an unsupported claim.
- **Privacy:** no resume text or PII in logs; uploads are stored under generated IDs outside the web root; deletion is supported.
- **Reliability:** each tool has a timeout; retries are limited, with exponential backoff and jitter; the workflow has a maximum step count; partial results are kept.
- **Security:** request size limits, upload validation, a bearer token required outside demo mode, a rate limit on run creation, and resume text treated as untrusted data (prompt-injection defence).
- **Accessibility:** keyboard-operable core journey, visible focus, labelled controls, no status shown by colour alone, and WCAG AA contrast.
- **Reproducibility:** pinned dependencies, offline tests, a single command each for tests and evaluation, and Docker Compose.

## 6. MVP scope
**In:** everything marked *Must* above, plus FR-14 and FR-15.
**Out of scope:** autonomous hiring, rejection or shortlisting; protected-attribute inference; background or identity checks; compensation advice; real email sending; ATS write integrations; multi-tenant organisations and SSO; OCR for image-only PDFs (these are detected and reported as unreadable).

## 7. Acceptance criteria (release gate for the MVP)
1. A recruiter can create a role and edit the extracted criteria.
2. Synthetic PDF and DOCX resumes upload and parse; invalid files are rejected with a clear reason.
3. Candidate profile fields link to source text.
4. Every criterion maps to evidence or is clearly marked *Not found*; no quote is absent from the resume.
5. Interview questions can be generated, edited and deleted.
6. A run's tool-call trace can be inspected in the UI.
7. Sending a follow-up is impossible without an approval record that matches the draft content; a duplicate send is a no-op.
8. No endpoint or UI path rejects, ranks for a decision, or hires a candidate automatically.
9. The full journey runs offline with `LLM_PROVIDER=mock`.
10. Tests and evaluation run with one command each and no paid credentials.
11. `docker compose up` starts the app.
12. The README describes only implemented behaviour and measured results.

## 8. Success metrics
Measured for the demo provider on 2026-12-17; see `EVALUATION.md`. The Anthropic provider: *Not evaluated yet*.
- **Primary:** criterion-to-evidence label accuracy and evidence F1 on the labelled synthetic set, compared with a keyword baseline.
- **Secondary:** field-level extraction precision and recall, unsupported-claim rate, missing-evidence detection rate, agent task success, tool-call success, approval-gate correctness, steps per task, p50/p95 latency, cost per task.

## 9. Risks
| Risk | Impact | Mitigation |
|---|---|---|
| Model invents qualifications | High | Verify every quote verbatim against the source; drop unsupported quotes and count them |
| Resume contains prompt-injection text | High | Treat resume text as data in delimited blocks; tools have no external side effects; the approval gate is enforced in code, not by the model |
| Bias through proxies (names, gaps, schools) | High | Matching uses only the criterion text and evidence spans; no name, age, gender or photo fields are extracted; fairness tests |
| Synthetic eval set is too small or too easy | Medium | Report its size and limits honestly; include messy and adversarial cases |
| Scope creep (11 screens, many test types) | Medium | Build the vertical slice first; label the rest *Planned* |
| PDF parsing quality varies | Medium | Report parse warnings; detect image-only PDFs; test with fixtures |
