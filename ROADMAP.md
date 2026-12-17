# Roadmap

## Milestone 1: product and design ✅
- [x] Personas, workflow, scope, criteria and acceptance tests (`docs/PRODUCT_BRIEF.md`)
- [x] Inspect design references and document actual findings (`DESIGN_INSPIRATION.md`)
- [x] Define UI screens and the workflow graph

## Milestone 2: core data workflow ✅
- [x] Role brief CRUD
- [x] Secure resume upload and parsing (PDF, DOCX)
- [x] Structured profile with source provenance

## Milestone 3: evidence-based copilot ✅
- [x] Criteria extraction and evidence mapping
- [x] Candidate review with evidence highlighted in the resume
- [x] Interview question generation and editing
- [ ] Side-by-side candidate comparison (*Planned*)

## Milestone 4: agent and safety ✅
- [x] LangGraph bounded workflow and typed tools
- [x] Run trace and failure recovery
- [x] Human approval gate for all side effects

## Milestone 5: portfolio release (mostly done)
- [x] Fixed evaluation set and baseline
- [x] Tests, CI workflow, Docker, security checks
- [x] Real screenshots, README, demo script
- [ ] CI green on GitHub (needs a push)
- [ ] Live-model evaluation with the Anthropic provider (needs a key)
- [ ] Demo video

## Next
1. Evaluate the Anthropic provider on dataset v1 and compare it with the rules engine (accuracy, dropped-quote rate, latency, cost).
2. Dataset v2: evaluate through PDF/DOCX extraction, add independent annotators, and add more layouts (tables, two-column).
3. Fix the layout-dependence failures: inline sections, resumes without headings, `yyyy/mm` dates.
4. Per-user accounts and a shared rate-limit store for multi-instance deployment.
5. A real email provider behind the existing approval gate (still draft-first).
