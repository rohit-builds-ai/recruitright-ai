# Runbook

## Local startup
Use the verified README quickstart and `.env.example`.

## Workflow troubleshooting
- Parse failure: retain status and actionable error; do not silently drop resume.
- Missing evidence: show `Not found in provided resume`, not an inferred qualification.
- Model/provider failure: retry within bounds or fall back to deterministic demo mode.
- Tool loop: enforce max steps and terminate safely.
- Email: default to draft-only; no send unless an explicit approval record exists.

## Privacy operations
Document access controls, retention window, deletion of resume files and derived records, and audit log retention.

## Rollback
Use versioned containers and database migrations. Document exact commands after deployment target is chosen.
