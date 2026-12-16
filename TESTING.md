# Testing Strategy

## Required layers
1. Unit: parsing, normalization, chunking, retrieval scoring, validation, state transitions.
2. Integration: representative end-to-end pipeline using local fixtures and test database/service containers where feasible.
3. API/contract: request/response schemas, status codes, auth, pagination, error formats.
4. UI/browser: core user journeys, keyboard navigation, responsive layout, loading/empty/error states.
5. Security: upload validation, authorization boundaries, injection handling, secret scanning, dependency audit.
6. Performance: representative throughput/latency and resource limits; record environment and methodology.
7. AI evaluation: fixed, versioned dataset; baseline comparison; error analysis; regression checks.
8. Agent workflow tests (where applicable): tool schema validation, step limits, retries, idempotency, approval gates, partial failure recovery.

## Deterministic test policy
- Mock or record model calls in tests. Tests must not require paid API credentials.
- Include offline demo fixtures, clearly labeled synthetic.
- Keep a small evaluation smoke test in CI; run larger evaluation manually.
- Avoid asserting brittle exact LLM prose. Assert schemas, evidence IDs, safety behavior, and task outcomes.

## Commands
Provide and document one-command targets where possible:
- `make lint`
- `make typecheck`
- `make test`
- `make test-integration`
- `make eval`
- `make security`
- `make verify`

Only report tests as passing after actually executing them. Record skipped tests and reasons.
