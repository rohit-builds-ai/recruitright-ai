# Architecture Decision Records

## ADR-001 — Evidence over opaque candidate scores
**Decision:** Show evidence, gaps and uncertainty for each criterion. The only summary is a transparent coverage count, e.g. "3 of 4 must-haves supported". There is no single numeric score.
**Reason:** Recruiters need explanations and human control. A combined score can hide missing or biased evidence. The master prompt says "Do not rely on a single opaque candidate score"; this overrides the product-vision note asking for a compatibility score.

## ADR-002 — Human approval for side effects
**Decision:** External emails and ATS writes are off by default. Sending needs an approval record whose content hash matches the draft being sent. Approval is checked in code, never by the model. Sending again is a no-op.
**Reason:** Prevents accidental messages and keeps the recruiter in charge.

## ADR-003 — Deterministic demo mode
**Decision:** `LLM_PROVIDER=mock` uses deterministic, rule-based extraction and matching, with no network. Its outputs are labelled "Demo provider" in the UI.
**Reason:** Reviewers can run the whole workflow without paid keys or real candidate data.

## ADR-004 — Database: PostgreSQL in production, SQLite fallback for zero setup (2026-12-17)
**Decision:** SQLAlchemy 2 with Alembic migrations, using portable types. `docker compose` runs PostgreSQL 16; Neon works through `DATABASE_URL`. When `DATABASE_URL` is unset, local development and unit tests use SQLite.
**Alternatives:** Neon only (needs an account and network, which breaks the offline demo); Postgres only (needs Docker for every test run).
**Trade-off:** Postgres-specific features (pgvector, JSONB indexes) are avoided in the MVP.

## ADR-005 — LangGraph for the analysis run, plain services for CRUD (2026-12-17)
**Decision:** Only the multi-step analysis (parse → match → questions → draft → stop for approval) is a LangGraph `StateGraph`. Each node calls a typed tool through a wrapper that adds a timeout, limited retries with backoff and jitter, a step counter and trace logging. Creating roles and uploading files are ordinary FastAPI services.
**Reason:** The graph is useful where there is branching, retrying and partial failure. Using agents for CRUD would add complexity with no benefit.

## ADR-006 — UI components: shadcn/ui (Radix) + Tailwind v4, informed by BoardUI (2026-12-17)
**Decision:** Use shadcn/ui components copied into the repo (MIT licence), Tailwind CSS v4 and TanStack Table. Follow the dashboard patterns studied in BoardUI (see `DESIGN_INSPIRATION.md`).
**Alternatives:** BoardUI components. BoardUI was studied, but its free-tier component list and full licence terms could not be confirmed from the fetched page, and the Pro templates are paid. This is a documented substitution, not a silent one, and can be revisited.

## ADR-007 — No embeddings or vector database in the MVP (2026-12-17)
**Decision:** Retrieve evidence by lexical matching over resume sections, using a skill-alias table. Semantic retrieval is *Planned*.
**Reason:** Resumes are short, so they don't need a vector index to fit in context. Adding embeddings is only worthwhile if the evaluation shows lexical matching misses paraphrased evidence. Then the improvement can be measured rather than assumed.

## ADR-008 — Authentication: bearer token outside demo mode (2026-12-17)
**Decision:** With `APP_ENV=demo`, the API is open on localhost. In any other environment it requires `API_TOKEN` as a bearer token. Multi-user accounts and SSO are out of MVP scope.
**Reason:** A single-user portfolio deployment needs a real access check without building a full identity system.

## ADR-009 — Task runner (2026-12-17)
**Decision:** A `Makefile` for Linux, macOS and CI, plus a `scripts/dev.py` task runner that works on Windows, where `make` is often missing.
