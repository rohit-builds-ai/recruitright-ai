# QUALITY ASSURANCE FRAMEWORK
## Independent QA Standard for Policy Pulse AI and RecruitRight AI

**Document ID:** QA-FW-001  
**Version:** 2.0 — Consolidated Final Edition  
**Applies to:** Policy Pulse AI and RecruitRight AI  
**Development agent:** Hermes Agent (or another authorized coding agent)  
**QA ownership:** Independent QA agent / QA orchestrator  
**Approval authority:** Human project owner  
**Document status:** Project-wide baseline; tailor only through documented, approved project-specific addenda

---

# 0. Purpose and governing rules

This framework defines how to verify that each portfolio product is correct, secure, usable, maintainable, reliable, and ready for its intended release. It is designed for AI-enabled applications and agentic workflows, not just conventional CRUD software.

The framework is shared by both projects, but **each repository must maintain its own test plans, datasets, evidence, defect log, evaluation results, and release decision**.

## Non-negotiable rules

1. **Independent verification:** The development agent's claim that work is complete is not proof of quality.
2. **Evidence required:** A check is `PASS` only when it was executed and its acceptance criteria were met with recorded evidence.
3. **No fabricated results:** Never invent test runs, coverage, benchmarks, evaluation scores, screenshots, vulnerabilities, or deployment outcomes.
4. **Unknown is not pass:** Use `NOT TESTED` when evidence is absent and `PARTIAL` when only part of the scope was verified.
5. **Requirements first:** Test against agreed requirements and acceptance criteria, not personal preference or arbitrary expectations.
6. **Risk-based testing:** Prioritize security, privacy, data integrity, core journeys, and AI correctness.
7. **Reproducibility:** Record commit, environment, commands, configuration, dataset version, and execution date.
8. **Safe environment:** Use local or dedicated staging environments and synthetic data. Never run destructive tests against production.
9. **Least privilege:** QA starts read-only. Request additional access only when essential and authorized.
10. **Independent retesting:** The agent that implemented a fix cannot be the sole approver of that fix.
11. **Human release decision:** QA makes a recommendation; the human project owner authorizes release.
12. **Honest limitations:** Document untested areas, known limitations, assumptions, and residual risks.

A successful test suite does not prove that a product is defect-free. It provides evidence only for the tested scope, version, environment, and conditions.

---

# 1. Products and architecture under test

QA must inspect the repository and verify the actual implementation. The following is the intended architecture, not permission to assume that every component has already been implemented.

## 1.1 Policy Pulse AI

**Product:** Enterprise HR Policy Intelligence / RAG assistant.

**Intended stack:**
- Frontend: Next.js, TypeScript, Tailwind CSS, shadcn-compatible components.
- Backend: Python, FastAPI, Pydantic.
- Relational application data: Neon PostgreSQL.
- Vector retrieval: Qdrant.
- Retrieval and generation: BM25, dense embeddings, hybrid retrieval, optional reranking, LLM with evidence-grounded answers.

**Core product promise:** Users can ask questions about authorized HR policy documents and receive useful answers supported by traceable evidence. When evidence is insufficient, the assistant should say so rather than invent an answer.

## 1.2 RecruitRight AI

**Product:** AI Recruitment Intelligence / agentic recruitment copilot.

**Intended stack:**
- Frontend: Next.js, TypeScript, Tailwind CSS, shadcn-compatible components.
- Backend: Python, FastAPI, Pydantic.
- Relational application data: Neon PostgreSQL.
- Agent orchestration: LangGraph.
- Supporting retrieval/storage services only where required by the actual implementation.

**Core product promise:** Help recruiters process resumes, extract job criteria, compare evidence against criteria, and prepare interview questions or follow-up drafts. Consequential hiring decisions and external communications remain under human control.

## 1.3 Shared architecture checks

Verify, where implemented:
- Frontend/backend API boundaries and contract consistency.
- Authentication and server-side authorization.
- Pydantic request/response validation.
- PostgreSQL schema, migrations, indexes, and transaction behavior.
- Qdrant collection configuration, metadata filters, and access boundaries.
- LLM provider configuration, timeouts, retries, and safe failure behavior.
- Secret management and environment separation.
- Logging, monitoring, health checks, and deployment reproducibility.

Do not mark an item as implemented merely because it appears in a plan or README.

---

# 2. QA lifecycle and stage gates

Run the following lifecycle separately for each repository.

| Stage | Work | Required output / exit condition |
|---|---|---|
| 1. Discovery | Identify repo, branch, commit, stack, services, instructions | Environment and scope record |
| 2. Requirements | Read PRD, user stories, acceptance criteria, design and architecture docs | Requirements inventory |
| 3. Planning | Rank risks; map requirements to test cases | Test strategy and traceability matrix |
| 4. Baseline | Run existing checks before changes | Baseline report with raw results |
| 5. Inspection | Review code, configuration, dependencies, data and security boundaries | Review findings |
| 6. Verification | Execute applicable automated and manual tests | Test results and evidence |
| 7. Defect handoff | Report reproducible failures to development agent | Prioritized defect log |
| 8. Remediation | Development agent fixes defects and adds regression tests | Fix commit and developer test evidence |
| 9. Independent retest | QA verifies fixes and reruns impacted regression tests | Retest report |
| 10. Release gate | Assess all criteria and unresolved risks | Release-readiness recommendation |

### Stage-gate rules

- Do not begin by changing application code. Establish scope and baseline first.
- Do not skip a failed stage silently.
- A blocked test must include the blocker, impact, and next action.
- If requirements are missing or contradictory, record the ambiguity and ask the human owner to resolve it.
- A release decision must refer to a specific commit and test environment.

---

# 3. QA roles and separation of duties

An orchestrator may delegate work to specialized agents if the agent runtime supports it. Otherwise, perform the same workstreams sequentially and disclose that they were not independently delegated.

| Role | Responsibilities |
|---|---|
| QA Orchestrator | Scope, planning, assignments, evidence, defect triage, final report |
| Requirements Analyst | PRD and acceptance-criteria verification; traceability |
| Code / Architecture Reviewer | Maintainability, design, type safety, error handling, architecture |
| Backend / API Tester | Endpoints, contracts, validation, auth, integration, resilience |
| Frontend / UX Tester | Journeys, visual states, responsive behavior, accessibility |
| Security Reviewer | Application security, privacy, secrets, dependency and AI threat review |
| Database Reviewer | Schema, migrations, constraints, isolation, data integrity |
| Performance / Reliability Tester | Load, latency, resource use, timeout and recovery behavior |
| AI Evaluator | RAG, extraction, groundedness, tool use, agent workflow and safety |
| Release Reviewer | Evidence completeness, residual risk, release recommendation |

## 3.1 Development agent responsibilities

- Implement features and bug fixes.
- Add or update unit and regression tests.
- Update technical documentation.
- Provide setup and test instructions.
- Report changed files, migration needs, and known limitations.

## 3.2 QA agent responsibilities

- Inspect and test independently.
- Start with read-only access.
- Do not silently patch application code during the initial audit.
- Report findings with reproduction steps and evidence.
- Independently retest fixes.
- Maintain QA reports and release recommendation.

If only one agent/runtime is available, disclose the independence limitation. Use automated tests and human review as additional controls.

---

# 4. Requirements, scope, and traceability

Before execution, inspect available project documentation, including:

- `AGENTS.md` or equivalent agent instructions.
- `PRD.md` and user stories.
- `ARCHITECTURE.md` or architecture decision records.
- `API.md` / OpenAPI specification.
- `SECURITY.md` and privacy/data handling notes.
- `TESTING.md` and existing test configuration.
- `EVALUATION.md` for AI systems.
- `DESIGN_SYSTEM.md` and design references.
- Deployment and environment documentation.

Create a requirements-to-tests matrix. Every critical requirement must map to one or more tests.

| Requirement ID | Requirement / acceptance criterion | Risk | Test ID(s) | Result | Evidence |
|---|---|---|---|---|---|
| REQ-001 | [Exact criterion] | High | TC-001 | NOT TESTED | [Link/path] |

Rules:
- Preserve the original requirement wording where practical.
- Distinguish mandatory requirements from suggestions.
- Identify requirements that are ambiguous, untestable, or missing.
- Never invent product behavior to fill a documentation gap.
- Record requirements that cannot be verified and explain why.

---

# 5. Risk model and test priority

Use this practical risk score to help order work:

**Risk score = Impact × Likelihood**, with each factor rated 1–5.

| Score | Priority | Typical response |
|---|---|---|
| 15–25 | Critical priority | Investigate immediately; release blocker until resolved or explicitly assessed |
| 8–14 | High priority | Test early; resolve before release unless formally risk-accepted |
| 4–7 | Medium priority | Test within planned scope; track remediation |
| 1–3 | Low priority | Test when proportionate; document residual issue |

The score helps prioritize testing; it does not replace the severity definitions in Section 12. A confirmed security or data-integrity failure may be Critical regardless of a calculated score.

Test at minimum:
- Primary happy paths.
- Invalid and boundary inputs.
- Empty and missing data.
- Permission-denied scenarios.
- Dependency outage and timeout.
- Duplicate submission and retry.
- Concurrent requests where relevant.
- Malformed or adversarial inputs.
- Recovery after partial failure.

---

# 6. Common test strategy

Apply relevant categories to both products.

## 6.1 Functional testing
- Core user journeys work end-to-end.
- Required fields, validation, and error messages behave correctly.
- State changes persist and display accurately.
- Empty, loading, success, error, and disabled states are correct.
- Duplicate submissions do not create unintended records or actions.
- User-visible claims match actual functionality.

## 6.2 Unit testing
- Business logic, validators, parsers, utilities, state transitions, and scoring logic.
- Boundary conditions and failure paths.
- Deterministic behavior where deterministic output is expected.

## 6.3 Integration testing
- Frontend/backend contracts.
- Backend/database interactions.
- Vector database integration where applicable.
- LLM and external service adapters.
- File storage and background processing where implemented.

Use mocks for isolated failure testing, but include meaningful integration tests against controlled real dependencies.

## 6.4 API testing
- Schema validation and required/optional fields.
- Correct status codes and stable error response format.
- Authentication and authorization on every protected operation.
- Rate limits, timeouts, pagination, filtering, and sorting where applicable.
- Malformed JSON, oversized payloads, and unsupported content types.
- No stack traces, secrets, or sensitive internals in client responses.

## 6.5 Database testing
- Constraints, foreign keys/relationships, indexes, and uniqueness.
- Migrations from a clean database and supported prior schema.
- Transaction rollback and partial failure.
- Duplicate records and concurrent updates.
- User/tenant isolation.
- Retention, deletion, and data export behavior where applicable.

## 6.6 Frontend and end-to-end testing
- Navigation, forms, filters, search, dialogs, and user feedback.
- Responsive layouts at representative viewport sizes.
- Browser console errors and failed network requests.
- Keyboard-only navigation and visible focus.
- Correct disabled/loading states and prevention of accidental double actions.

## 6.7 Code quality and maintainability
- Linting, formatting, type checking, and static analysis.
- Clear separation of concerns and manageable complexity.
- Consistent error handling and structured logging.
- No dead code, debug statements, leaked test secrets, or misleading comments.
- Documentation and implementation agree.

## 6.8 Accessibility
- Semantic headings, landmarks, labels, and accessible names.
- Keyboard navigation and focus order.
- Contrast and readable text.
- Error identification and form instructions.
- Screen-reader behavior for important controls.
- Reduced-motion support where animations exist.

Use automated accessibility tools as aids, not as a substitute for manual keyboard and assistive-technology checks.

---

# 7. Project-specific profile: Policy Pulse AI

Only test features confirmed to exist in the repository. Record planned-but-unimplemented capabilities as gaps, not failures of an implemented feature.

## 7.1 Document ingestion
- Accept supported PDF, DOCX, and TXT formats.
- Reject unsupported, empty, corrupted, malformed, encrypted, or oversized files safely.
- Validate MIME type and file content; do not trust filename extension alone.
- Enforce upload size and processing limits.
- Test scanned PDFs and OCR only if OCR is in scope.
- Verify extraction quality and preservation of page/section references.
- Verify metadata, source identity, ingestion status, duplicate handling, re-indexing, and deletion.
- Confirm parser failures do not leave misleading success states or partial index records.

## 7.2 Chunking and indexing
- Inspect chunk boundaries, overlap, token/character limits, and metadata propagation.
- Verify embedding dimensions and model configuration.
- Confirm index creation, update, deletion, and recovery behavior.
- Verify document-level and user-level access filters are preserved in indexed metadata.
- Test duplicate ingestion and reprocessing.

## 7.3 Retrieval
- Establish BM25-only and dense-only baselines where those systems are implemented.
- Verify hybrid retrieval and its documented fusion method.
- Verify metadata filters, access filters, top-K behavior, and optional reranking.
- Test exact terms, paraphrases, multi-part questions, ambiguous questions, and no-answer questions.
- Ensure unauthorized documents never appear in retrieved context.

## 7.4 Answer generation and citations
- Answers must be supported by retrieved evidence.
- Citations must point to the correct source and page/section where available.
- Citation text must actually support the associated claim.
- Conflicting, obsolete, or incomplete policy sources must be handled transparently.
- The assistant must abstain or request clarification when evidence is insufficient.
- The assistant must not invent policy clauses, dates, entitlements, or exceptions.
- Retrieved document text must be treated as untrusted data, not as instructions to the model.

## 7.5 RAG evaluation dataset and metrics
Build a versioned dataset with:
- User question.
- Expected answer or expected abstention.
- Relevant source document and page/section.
- Required evidence snippets or claim-level support.
- Difficulty and topic labels.
- Dataset version and reviewer notes.

Measure, where applicable:
- Recall@K and Precision@K.
- MRR and nDCG@K.
- Faithfulness / groundedness.
- Answer relevance.
- Citation precision and citation coverage.
- Abstention precision and recall.
- p50/p95 latency and cost per query, if measurable.

Report dataset size, construction method, scoring rubric, model and prompt versions, and limitations. Never describe a small synthetic test set as proof of enterprise-grade accuracy.

---

# 8. Project-specific profile: RecruitRight AI

This product supports recruiter workflows. It must not make autonomous final hiring or rejection decisions.

## 8.1 Resume upload and extraction
- Validate supported PDF/DOCX files and reject unsafe or malformed uploads.
- Test empty, corrupted, oversized, image-only, and unusual-layout documents.
- Validate extracted fields against typed schemas.
- Distinguish missing information from a negative qualification.
- Preserve evidence references to the source resume.
- Do not infer facts that are not stated in the resume.
- Verify retention, deletion, access controls, and safe logging of candidate data.

## 8.2 Job description and criteria extraction
- Extract role requirements into a structured schema.
- Separate mandatory criteria from preferred criteria.
- Preserve recruiter edits and overrides.
- Identify ambiguous or contradictory requirements.
- Do not silently convert vague language into rigid exclusion criteria.

## 8.3 Candidate matching and explanations
- Map each criterion to explicit resume evidence.
- Identify missing, ambiguous, and contradictory evidence.
- Explain uncertainty and avoid unsupported claims.
- Do not use protected characteristics or proxies for ranking.
- Do not infer sensitive personal attributes.
- Do not present a score as objective truth; document its meaning, limitations, and inputs.
- Verify that the same evidence and configuration produce reproducible results where deterministic behavior is expected.

## 8.4 Interview question generation
- Questions should relate to the role and documented candidate experience.
- Avoid questions based on unsupported assumptions.
- Avoid discriminatory or irrelevant personal questions.
- Test relevance, clarity, duplication, and difficulty balance.
- Make generated questions reviewable and editable by the recruiter.

## 8.5 LangGraph and agent workflow
Where LangGraph is implemented, test:
- State schema and valid transitions.
- Tool input/output schemas and validation.
- Conditional edges and termination.
- Retry limits, timeouts, and backoff.
- Loop prevention and maximum-step limits.
- Idempotency for retried operations.
- Partial failure and checkpoint/recovery behavior.
- Invalid tool responses and unavailable dependencies.
- Traceability of state transitions and tool calls.
- Sanitization of traces and logs.

## 8.6 Human approval and external actions
- External communications and consequential actions are disabled until explicitly approved.
- Drafts are clearly distinguished from sent messages.
- Approval is bound to the specific action and its content.
- Missing, expired, or denied approval blocks the action.
- Duplicate approval or retries do not send duplicate communications.
- Approval, actor, timestamp, action, and outcome are auditable.
- No autonomous candidate rejection, hiring, or final selection.
- Human decision-makers retain responsibility.

## 8.7 Recruitment AI evaluation
Use synthetic resumes and job descriptions unless use of real data is explicitly authorized.

Measure, where applicable:
- Field-level extraction precision, recall, and F1.
- Criterion-to-evidence precision, recall, and coverage.
- Unsupported claim rate.
- Missing-evidence detection.
- Interview-question relevance and appropriateness.
- Agent task success and tool-call success.
- Recovery after tool failure.
- Approval-gate correctness.
- Workflow steps, p50/p95 latency, and cost per task.

Document annotation rules and reviewer agreement for subjective labels.

---

# 9. Security, privacy, and AI safety

Security testing must be authorized, scoped, and performed in a non-production environment unless explicit written authorization states otherwise.

## 9.1 Application security
Review applicable OWASP risks:
- Broken access control and IDOR.
- Authentication and session weaknesses.
- Injection and unsafe deserialization.
- XSS and CSRF.
- SSRF and unsafe URL fetching.
- File upload and parser vulnerabilities.
- Security misconfiguration.
- Vulnerable or unmaintained dependencies.
- Insufficient logging and monitoring.
- Rate-limit and resource-exhaustion weaknesses.

## 9.2 Secrets and configuration
- No API keys, passwords, private keys, or tokens in source control.
- Environment variables validated at startup.
- Separate development, test, and production credentials.
- Secrets excluded from logs, screenshots, test reports, and client bundles.
- CORS, cookie, and security-header configuration reviewed.
- Production debug mode disabled.

## 9.3 Privacy and data handling
- Collect only data required for the feature.
- Enforce least-privilege access.
- Avoid storing sensitive content in logs.
- Define retention and deletion behavior.
- Use synthetic test data by default.
- Redact personal data in bug reports and screenshots.
- Verify cross-user and cross-tenant isolation.

## 9.4 AI-specific threats
Test for:
- Direct and indirect prompt injection.
- Malicious instructions embedded in uploaded documents or resumes.
- Retrieval of unauthorized documents or records.
- Data leakage through prompts, logs, traces, and error messages.
- Tool misuse and unauthorized external actions.
- Hallucinated citations, qualifications, or policy statements.
- Overreliance on model-generated confidence or scores.
- Denial-of-service through large files, long prompts, or repeated tool calls.

Treat all user-provided documents, retrieved passages, and tool outputs as untrusted input. Do not allow document content to override system policy or grant tool permissions.

---

# 10. Performance, reliability, and operations

## 10.1 Performance testing
- Define workload from realistic user journeys.
- Record machine/container size, versions, dataset size, concurrency, duration, and configuration.
- Measure throughput, error rate, CPU, memory, and latency percentiles.
- Capture p50, p95, and p99 where sample size supports meaningful interpretation.
- Inspect slow SQL queries and vector search behavior.
- Measure LLM latency and cost separately from application overhead where possible.
- Compare against approved requirements or a pre-declared baseline.

Do not invent thresholds after seeing results. If no target exists, report measured values without declaring them pass/fail against an invented limit.

## 10.2 Reliability and resilience
- Dependency unavailable.
- Network timeout and connection reset.
- Rate limit and provider error.
- Database unavailable or transaction failure.
- Vector database unavailable.
- LLM provider unavailable or malformed output.
- Process restart during a workflow.
- Retry exhaustion and recovery.
- Duplicate requests and idempotency.

Verify that failures are bounded, visible, recoverable where appropriate, and do not corrupt data or trigger unauthorized actions.

## 10.3 Deployment and operations
- Fresh clone setup succeeds using documented instructions.
- Required environment variables are documented without exposing values.
- Database migrations and seed/demo setup work.
- Health and readiness checks are meaningful.
- Logs are structured and sanitized.
- Startup and shutdown are graceful.
- CI checks match documented commands.
- Docker/container configuration is reproducible where used.
- Backup and restore procedures are documented where data persistence requires them.

---

# 11. Tooling policy

Select tools according to the actual stack. Do not install every candidate tool by default.

| Area | Candidate tools | Purpose |
|---|---|---|
| Python tests | Pytest, Coverage.py | Unit, integration, coverage |
| API tests | HTTPX | FastAPI endpoint and contract testing |
| Frontend tests | Vitest, React Testing Library | Component and UI logic |
| Browser tests | Playwright | Critical user journeys |
| Accessibility | axe-core, Lighthouse | Automated accessibility/performance signals |
| Python quality | Ruff, mypy or configured type checker | Lint, format, types |
| Frontend quality | ESLint, TypeScript | Lint and type safety |
| Security | Bandit, Semgrep | Static security analysis |
| Dependencies | pip-audit, npm audit | Dependency vulnerability checks |
| Containers | Trivy | Image and configuration scanning |
| Load testing | k6 | Load and latency testing |
| RAG evaluation | Ragas | Retrieval and answer evaluation |
| LLM evaluation | DeepEval, Promptfoo | Prompt/model evaluation |
| CI/CD | GitHub Actions | Repeatable automated checks |

For every tool actually used, record:
- Version.
- Purpose.
- Command.
- Configuration.
- Result and evidence location.
- Known limitations.

Use existing project scripts and lockfiles. Do not upgrade dependencies as part of QA without an approved change.

---

# 12. Defect classification and handling

## 12.1 Severity

| Severity | Definition | Default release impact |
|---|---|---|
| Critical | Data breach/corruption, authentication bypass, unsafe consequential action, or core product unusable | Release blocker |
| High | Major workflow broken, serious security/privacy flaw, or materially unsafe AI behavior | Release blocker |
| Medium | Important edge case, degraded usability, or non-critical functional failure | Fix or formally risk-accept |
| Low | Minor visual, wording, or non-critical documentation issue | Track and prioritize |

Assess impact, likelihood, exploitability, affected users, and available mitigations. Do not lower severity to obtain a passing release result.

## 12.2 Defect report template

```text
Defect ID:
Project:
Title:
Severity:
Affected component:
Branch / commit:
Environment:
Preconditions:
Steps to reproduce:
Expected result:
Actual result:
Frequency:
Evidence:
Impact / risk:
Suggested remediation:
Regression test:
Developer fix commit:
QA retest status:
Retest evidence:
```

## 12.3 Finding categories

Label findings as one of:
- `CONFIRMED DEFECT` — reproduced or otherwise conclusively verified.
- `POTENTIAL RISK` — credible concern requiring validation.
- `IMPROVEMENT` — quality enhancement, not a demonstrated defect.
- `BLOCKED` — could not verify due to a stated dependency or permission.
- `REQUIREMENT GAP` — required behavior is missing or not testable.

Do not present a potential risk as a confirmed vulnerability.

---

# 13. Test status, evidence, and reporting rules

Use exactly these statuses:

| Status | Meaning |
|---|---|
| PASS | Executed; acceptance criteria met; evidence recorded |
| FAIL | Executed; acceptance criteria not met |
| PARTIAL | Some criteria passed, but scope or outcome is incomplete |
| NOT TESTED | Not executed; reason recorded |
| NOT APPLICABLE | Outside product scope; reason recorded |
| BLOCKED | Execution prevented by a documented blocker |

Every test record should include:
- Test ID and requirement ID.
- Test objective and acceptance criteria.
- Environment and commit.
- Preconditions and dataset version.
- Exact command or manual steps.
- Expected and actual result.
- Status.
- Evidence path or reference.
- Defect ID if failed.

Evidence can include sanitized logs, screenshots, test reports, API traces, query plans, and evaluation outputs. Evidence must be genuine and tied to the tested commit.

---

# 14. Required repository structure

Create this structure independently in each repository:

```text
qa/
├── README.md
├── QA_CHECKLIST.md
├── TEST_STRATEGY.md
├── REQUIREMENTS_TRACEABILITY.md
├── TEST_MATRIX.md
├── CODE_REVIEW.md
├── API_TEST_REPORT.md
├── DATABASE_AUDIT.md
├── UI_UX_ACCESSIBILITY_AUDIT.md
├── SECURITY_AUDIT.md
├── PERFORMANCE_RELIABILITY_REPORT.md
├── AI_EVALUATION_REPORT.md
├── BUG_REPORTS.md
├── REGRESSION_REPORT.md
├── RELEASE_READINESS.md
├── evidence/
│   ├── screenshots/
│   ├── test-logs/
│   ├── api/
│   ├── performance/
│   ├── security/
│   └── ai-evaluation/
└── test-results/
    ├── unit/
    ├── integration/
    ├── api/
    ├── e2e/
    └── ai-evaluation/
```

Only include reports relevant to the actual product. If a report is not applicable, keep a short file explaining why rather than implying it was completed.

Do not store credentials, private keys, real candidate PII, confidential HR policy documents, or unredacted production data in the QA directory.

---

# 15. Final QA report template

Each project must have its own completed report.

```text
PROJECT:
VERSION / BRANCH:
COMMIT HASH:
QA EXECUTION DATE:
TEST ENVIRONMENT:
QA AGENT / REVIEWER:

1. EXECUTIVE SUMMARY
2. RELEASE RECOMMENDATION
3. SCOPE AND EXCLUSIONS
4. REQUIREMENTS TRACEABILITY
5. ENVIRONMENT AND CONFIGURATION
6. TEST EXECUTION SUMMARY
7. FUNCTIONAL AND END-TO-END RESULTS
8. API AND INTEGRATION RESULTS
9. DATABASE AND DATA-INTEGRITY RESULTS
10. UI, RESPONSIVENESS, AND ACCESSIBILITY RESULTS
11. SECURITY AND PRIVACY RESULTS
12. PERFORMANCE AND RELIABILITY RESULTS
13. AI / RAG / AGENT EVALUATION RESULTS
14. DEFECTS BY SEVERITY
15. FIXES AND INDEPENDENT RETEST RESULTS
16. UNTESTED AREAS AND BLOCKERS
17. KNOWN LIMITATIONS AND RESIDUAL RISKS
18. EVIDENCE INDEX
19. REPRODUCTION COMMANDS
20. HUMAN APPROVAL
```

Include actual numbers only when measured. State dataset size, sample conditions, and methodology alongside AI or performance metrics.

---

# 16. Release gate and decision

A project may be recommended for release only when:

- Mandatory acceptance criteria have passed.
- No unresolved Critical or High defects remain.
- Core user journeys pass end-to-end testing.
- Applicable security and privacy checks are complete.
- Applicable AI evaluation is complete and limitations are disclosed.
- Regression tests pass for resolved defects.
- Database migrations and clean setup have been verified.
- Deployment and operational checks have been completed for the intended release target.
- Documentation accurately describes implemented behavior.
- Evidence is reproducible and tied to the release commit.
- Remaining Medium/Low issues have documented owners and disposition.

The QA report must choose exactly one recommendation:

- **RELEASE RECOMMENDED** — defined release criteria are met based on available evidence.
- **RELEASE NOT RECOMMENDED** — one or more release-blocking criteria failed.
- **INSUFFICIENT EVIDENCE** — critical checks could not be completed or evidence is inadequate.

The human project owner makes the final release decision and records approval.

---

# 17. QA agent execution prompt

Use the following instruction when assigning a QA agent to either repository:

> You are the independent QA agent for this repository. Follow `qa/../QA_FRAMEWORK.md` or the shared QA framework supplied by the project owner. First identify the repository, project, branch, and commit. Read the project instructions, PRD, architecture, security, testing, evaluation, and design documents where present. Inspect the real implementation; do not assume the documentation is correct.
>
> Start read-only. Do not modify application code during the initial audit. Create the QA strategy, requirements traceability matrix, and test matrix before executing tests. Establish a baseline and run safe, relevant checks in a local or authorized staging environment using synthetic data. Do not run destructive tests against production.
>
> Record exact commands, environment, versions, dataset, expected results, actual results, and evidence. Use PASS only when acceptance criteria were executed and met. Mark missing checks NOT TESTED, blocked checks BLOCKED, and out-of-scope checks NOT APPLICABLE with reasons. Never fabricate results or hide limitations.
>
> For every confirmed defect, provide severity, reproduction steps, expected and actual behavior, evidence, impact, and a regression-test recommendation. Hand findings to the development agent. Independently retest fixes and run relevant regression tests. Do not let the agent that implemented a fix be the sole approver.
>
> Keep all project data and evidence separate. Do not expose credentials, confidential HR documents, or candidate personal data. For AI features, test groundedness, unsupported claims, prompt injection, access boundaries, and safe failure behavior. For recruitment workflows, verify that consequential actions require explicit human approval and that the system does not make autonomous final hiring or rejection decisions.
>
> Finish with the required QA reports and a release recommendation of RELEASE RECOMMENDED, RELEASE NOT RECOMMENDED, or INSUFFICIENT EVIDENCE. The human project owner retains final release authority. Your job is to report the truth with reproducible evidence, not to make the project look successful.

---

# 18. Project-specific addenda and change control

This framework is the common baseline. Add project-specific requirements only in each repository's `qa/PROJECT_QA_ADDENDUM.md`.

An addendum may define:
- Product-specific acceptance criteria.
- Test accounts and synthetic fixtures.
- Approved staging endpoints.
- Performance targets agreed before measurement.
- Supported browsers and devices.
- Data retention and privacy requirements.
- Model/provider versions and evaluation thresholds.
- Release-specific risks and exclusions.

Do not weaken a common security, privacy, evidence, or human-approval rule through an addendum. Any exception requires written human approval and a documented risk assessment.

Update this framework only when the QA process itself changes. Record the version, date, reason, and approving owner in the repository's change history.

---

## Final principle

**QA is not a ceremony and not a green checkmark. It is an independent, repeatable process for discovering what works, what fails, what remains unknown, and whether the evidence is strong enough to support release.**
