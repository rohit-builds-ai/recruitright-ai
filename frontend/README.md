# RecruitRight AI: frontend

Next.js (App Router) + TypeScript + Tailwind CSS v4 + shadcn/ui (Base UI primitives) + TanStack Query.

All data is fetched in the browser from same-origin `/api/*`, which `next.config.ts` rewrites to the FastAPI
backend (`BACKEND_URL`, default `http://127.0.0.1:8000`). See the repository root `README.md` for setup.

```bash
npm ci
npm run dev          # http://localhost:3000 (backend must be running)
npm run lint && npm run typecheck && npm run build
npm run test:e2e     # needs backend + frontend running; PW_CHANNEL=chrome to use an installed Chrome
```

Key files: `src/lib/types.ts` (API contract mirror of `backend/app/schemas.py`), `src/lib/api.ts` (typed client),
`src/app/candidates/[candidateId]/` (evidence review, approval gate, run trace).
