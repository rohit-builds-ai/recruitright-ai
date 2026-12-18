# Defect log

Found during the QA pass of 2026-12-17. Both defects were fixed and retested **by the same agent that
wrote the code**. The independent retest that `QA_FRAMEWORK_FINAL.md` rule 10 requires is still open.

## QA-001: Analysis changes the candidate's pipeline stage without a recruiter

| Field | Value |
|---|---|
| Category | CONFIRMED DEFECT |
| Severity | Medium. It breaks requirement FR-14, and the dashboard tells users something false. It is not a hiring decision: "reviewing" is a workflow stage, not an outcome. |
| Component | `backend/app/agent/tools.py` (`match_candidate`) |
| Found at | commit `0ed8fa6`, Docker stack (PostgreSQL 16), demo provider |
| Steps | 1. Create a role. 2. Upload a resume; the candidate's stage is `new`. 3. `POST /api/candidates/{id}/runs` and wait for it to finish. 4. `GET /api/candidates/{id}`. |
| Expected | The stage stays `new`. FR-14 says stages are "set manually by the recruiter only", and the dashboard says "Stages only change when a recruiter changes them." |
| Actual | The stage is `reviewing`. |
| Evidence | Probe P20 failed in the first run (`stage=reviewing`; that output was not saved) and passes after the fix (`qa/evidence/api/probes.json`). |
| Fix | Removed the automatic transition. Fix commit `fa8b19a`. |
| Regression test | `test_end_to_end_recruiter_journey` now asserts `stage == "new"` after analysis. It failed before the fix and passes after it. |
| Retest | PASS (same agent): 102 backend tests, 15 E2E tests, 34 probes. Independent retest: **open**. |

## QA-002: No Content-Security-Policy header on the frontend

| Field | Value |
|---|---|
| Category | CONFIRMED DEFECT (missing hardening). No exploit was shown. React escapes output, and the source has no `dangerouslySetInnerHTML`. |
| Severity | Low |
| Component | `frontend/next.config.ts` |
| Found at | commit `0ed8fa6`, Docker stack |
| Steps | `curl -I http://127.0.0.1:3000` |
| Expected | A `Content-Security-Policy` header alongside the other security headers. |
| Actual | `nosniff`, `Referrer-Policy`, `X-Frame-Options` and `Permissions-Policy` were sent, but no CSP. |
| Evidence | Probe P28 failed (`missing=['content-security-policy']`; that output was not saved) and passes after the fix. |
| Fix | Added a CSP: `default-src 'self'`, `object-src 'none'`, `base-uri 'self'`, `form-action 'self'`, `frame-ancestors 'none'`, `connect-src 'self'`. Scripts still need `'unsafe-inline'` because Next.js renders inline scripts without a nonce here. This is recorded as residual risk R4. Fix commit `fa8b19a`. |
| Regression test | `core pages load with the CSP header and no CSP violations` in `frontend/e2e/a11y.spec.ts`. |
| Retest | PASS (same agent). Independent retest: **open**. |

## Not a defect

- **P15 in the first probe run.** The probe uploaded the same resume content twice under two filenames. The
  app correctly rejected the second upload as `duplicate`. I fixed the probe, not the app.
