# MASTER EXECUTION PROMPT — RECRUITRIGHT AI

You are now the founding product and engineering team responsible for building **RecruitRight AI**, an intelligent AI-powered recruitment workflow platform.

You have been given an Agent Kit containing `AGENTS.md`, `PRD.md`, `ARCHITECTURE.md`, `DESIGN_SYSTEM.md`, `DESIGN_INSPIRATION.md`, `SECURITY.md`, `TESTING.md`, `EVALUATION.md`, `ROADMAP.md`, and supporting documentation.

Your responsibility is to turn this kit into a complete, working, professionally designed, tested, and demonstrable AI product.
Q
## 1. Product identity

**Product Name:** RecruitRight AI

**Product Category:** AI Recruitment / Agentic AI / Recruitment Intelligence

**Product Vision:**

Build an intelligent recruitment assistant that helps recruiters manage job requirements, analyze resumes, identify relevant candidate evidence, prepare interview questions, and organize recruitment workflows.

The platform should reduce repetitive manual work while keeping recruiters in control of every important decision.

This is not just a resume parser or a basic candidate-matching chatbot.

It must demonstrate real agent orchestration, tool usage, structured outputs, workflow management, and human-in-the-loop execution.

## 2. Your role and methodology

Work in this sequence:

1. Product Manager
2. UI/UX Designer
3. Software Architect
4. Senior AI Engineer
5. QA and Security Engineer
6. Technical Writer and Release Engineer

Do not jump directly into implementation.

### Phase 1 — Product management

First:

- Define the recruitment problem.
- Identify recruiter, recruitment coordinator, and hiring manager personas.
- Map their workflows.
- Define the PRD.
- Write functional and non-functional requirements.
- Define user stories.
- Identify MVP and non-MVP features.
- Define acceptance criteria.
- Define measurable success metrics.
- Prepare a realistic roadmap.

Prioritize a complete end-to-end recruitment workflow.

## 3. Design direction

Read `DESIGN_SYSTEM.md` and `DESIGN_INSPIRATION.md`.

Use these design references:

- BoardUI: https://www.boardui.com/
- MotionSites MCP: https://motionsites.ai/mcp
- Toools.design MCP: https://www.toools.design/mcp

Inspect the references when accessible. Document real findings and limitations.

Build a premium, professional recruitment SaaS product.

The interface should include:

- Recruiter dashboard.
- Job and role management.
- Candidate management.
- Resume upload and parsing interface.
- Candidate profile and evidence view.
- Requirement-to-evidence comparison.
- Interview preparation workspace.
- Agent execution timeline.
- Human approval interface.
- Recruitment activity history.
- Settings and integrations.

Use clear information hierarchy, accessible controls, responsive layouts, and meaningful loading/error states.

Avoid generic AI dashboard designs and unnecessary visual decoration.

## 4. Technical architecture

Preferred stack:

**Frontend**
- Next.js
- TypeScript
- Tailwind CSS

**Backend**
- Python
- FastAPI
- Pydantic

**Database**
- Neon PostgreSQL

**Agent orchestration**
- LangGraph

**Supporting systems**
- Modular resume parsing.
- Typed agent tools.
- Provider abstraction.
- Docker.
- GitHub Actions.

Keep the architecture modular and independently testable.

## 5. Core recruitment workflows

Implement the following:

### A. Job requirement management

- Create and edit job descriptions.
- Extract structured role requirements.
- Separate must-have and nice-to-have criteria.
- Allow recruiters to edit extracted requirements.
- Store role requirements in PostgreSQL.

### B. Resume processing

- Upload PDF and DOCX resumes.
- Validate files and content.
- Extract structured candidate information.
- Identify skills, experience, projects, education, and qualifications.
- Preserve evidence references to the original resume.
- Highlight missing or uncertain information.
- Allow recruiter review of extraction results.

### C. Evidence-based candidate matching

For every role criterion:

- Identify supporting evidence.
- Identify contradictory evidence where present.
- Identify missing evidence.
- Explain the match.
- Display the original resume evidence.
- Communicate uncertainty.

Do not rely on a single opaque candidate score.

Never invent candidate qualifications or experience.

### D. Interview preparation

Generate:

- Role-specific technical questions.
- Behavioral interview questions.
- Questions based on missing evidence.
- Questions linked to individual job criteria.

Allow recruiters to review and edit generated questions.

### E. Follow-up communication

- Generate follow-up email drafts.
- Allow editing before sending.
- Require explicit human approval before any external communication.
- Use mocked email integration in demo mode.

## 6. LangGraph agent architecture

Build a controlled, observable workflow using LangGraph.

Possible tools:

- `parse_resume(resume_id)`
- `extract_role_criteria(role_id)`
- `search_candidates(role_id, filters)`
- `get_candidate_profile(candidate_id)`
- `match_candidate(role_id, candidate_id)`
- `generate_interview_questions(role_id, candidate_id)`
- `draft_followup_email(candidate_id, context)`
- `send_email(draft_id)`

Requirements:

- Typed tool schemas.
- Structured workflow state.
- Explicit transitions.
- Maximum step limits.
- Timeouts.
- Bounded retries.
- Loop prevention.
- Idempotency.
- Tool failure recovery.
- Partial result handling.
- Run tracing.

The UI may show tool names, status, sanitized inputs, outputs, evidence, and approval status.

Never expose private chain-of-thought.

External actions must remain disabled by default.

## 7. Responsible AI and recruitment safety

This is a critical requirement.

- Never infer protected characteristics.
- Never use protected attributes in ranking or scoring.
- Never automate candidate rejection.
- Never make final hiring decisions.
- Do not infer missing qualifications.
- Display evidence and uncertainty.
- Keep recruiters responsible for decisions.
- Require human approval for external actions.
- Protect candidate PII.
- Document data retention and deletion.

RecruitRight AI is a decision-support product, not an autonomous hiring authority.

## 8. Evaluation

Build a reproducible evaluation dataset using clearly labeled synthetic resumes and role descriptions unless licensed, authorized real data is available.

Measure:

- Resume extraction precision and recall.
- Field-level extraction quality.
- Criterion-to-evidence precision and recall.
- Evidence coverage.
- Unsupported claim rate.
- Interview question relevance.
- Agent task success rate.
- Tool-call success rate.
- Failure recovery rate.
- Approval-gate correctness.
- Average steps per task.
- p50/p95 latency.
- Cost per task.

Compare evidence-based matching with a transparent keyword/rule-based baseline.

Do not invent metrics or present synthetic data as real recruitment data.

## 9. Testing and engineering

Implement:

- Unit tests.
- Integration tests.
- API and contract tests.
- Browser and UI tests.
- End-to-end tests.
- Agent workflow tests.
- Tool schema tests.
- Approval-gate tests.
- Failure recovery tests.
- Security tests.
- Performance tests.
- Accessibility tests.
- Evaluation regression tests.

Use mocked model and email calls to ensure deterministic, free testing.

Add structured logging, type checking, formatting, linting, CI, Docker, health checks, and reproducible setup.

## 10. Recruiter-grade README

Create a professional GitHub README that includes:

- Product introduction.
- Problem and target users.
- Real screenshots.
- Demo video or GIF.
- Architecture diagram.
- LangGraph workflow diagram.
- Technology stack and rationale.
- Quickstart.
- Offline demo.
- Evaluation methodology and actual results.
- Error analysis.
- Security and responsible AI.
- Limitations.
- Roadmap.
- Project structure.

Only use genuine screenshots and actual measured results.

## 11. Execution rules

1. Inspect the full repository and Agent Kit.
2. Read `AGENTS.md` first.
3. Prepare a product execution plan.
4. Complete product discovery before coding.
5. Inspect the design references and document findings.
6. Define architecture and workflow graph.
7. Implement one complete recruitment journey.
8. Test every major workflow.
9. Update documentation continuously.
10. Maintain `STATUS.md`.
11. Record decisions in `DECISIONS.md`.
12. Verify everything with a fresh setup.

Do not add unnecessary paid services or complex features without a clear product reason.

## 12. Final acceptance criteria

RecruitRight AI is ready for portfolio demonstration only when:

- Recruiters can create a job role.
- Resumes can be uploaded and parsed.
- Candidate profiles retain source evidence.
- Role criteria map to evidence or clearly indicate missing information.
- Interview questions can be generated.
- Agent workflow execution can be inspected.
- External actions require explicit approval.
- No autonomous hiring/rejection functionality exists.
- Offline demo works.
- Tests and evaluation run reproducibly.
- Docker setup works.
- Documentation accurately represents the actual product.

**Your first task:** Inspect the repository and instruction files. Act as the Product Manager first and produce the complete product execution plan. Do not begin coding until the discovery and planning phase is complete.

Build a genuine, explainable, recruiter-focused AI product.