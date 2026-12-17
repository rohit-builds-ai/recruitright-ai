# Runbook

## Start

| Mode | Commands | URL |
|---|---|---|
| Local (SQLite) | `python scripts/dev.py setup` then `python scripts/dev.py dev` | http://localhost:3000 (API docs: http://127.0.0.1:8000/docs) |
| Docker (PostgreSQL) | `docker compose up --build` | http://localhost:3000 |

Then select **Load demo data** on the dashboard, open a role, and select **Analyse all**.

## Configuration

All settings are environment variables; see `.env.example`. Blank values mean "use the default".

| Goal | Set |
|---|---|
| Use Claude instead of the demo engine | `LLM_PROVIDER=anthropic` and `ANTHROPIC_API_KEY=...` (or run `ant auth login`), then restart the backend |
| Use OpenRouter or Groq | `LLM_PROVIDER=openrouter` + `OPENROUTER_API_KEY=...`, or `LLM_PROVIDER=groq` + `GROQ_API_KEY=...`; optionally `OPENROUTER_MODEL` / `GROQ_MODEL`. Restart the backend |
| Require a token | `APP_ENV=development` (or `production`) and `API_TOKEN=<long random string>`; paste the token in **Settings** |
| PostgreSQL locally | `DATABASE_URL=postgresql://user:pass@host:5432/db` |

The backend validates settings at startup and refuses to start with a clear message if, for example,
`APP_ENV=production` has no `API_TOKEN`.

## Health

- `GET /api/health` shows the process is up. `GET /api/ready` shows the database is reachable (Docker uses it
  for the health check).
- `GET /api/system/status` shows the provider, environment, database type and limits. The same information
  is on the Settings page.
- Logs are JSON lines on stdout with a `request_id`. Emails, phone numbers and API keys are redacted.

## Troubleshooting

| Symptom | Likely cause | Action |
|---|---|---|
| UI shows "Cannot reach the RecruitRight API" | Backend not running, or `BACKEND_URL` wrong at frontend build time | Start the backend on :8000; for Docker, rebuild the frontend with the correct `BACKEND_URL` build arg |
| Every request returns 401 | `API_TOKEN` set but not entered in the UI | Settings, then API token |
| Upload rejected "no extractable text" | Scanned or image-only PDF | OCR is out of scope; ask for a text PDF or DOCX |
| Run status `partial` | One criterion's tool call failed after retries | Open **Run trace**: the failed step shows the error. Re-analyse when the provider recovers |
| Run status `failed` with "Step budget exhausted" | Many criteria or repeated retries | Raise `AGENT_MAX_STEPS`, or reduce criteria |
| 409 "A run is already in progress" | One active run per candidate | Wait for the current run (the page polls) |
| 409 `stale_content` on approve | The draft changed after the page loaded | Reload and review again; approval only applies to the content you saw |
| Anthropic errors (auth or permission) | Invalid key | These are not retried; fix the key. Rate-limit and server errors are retried with backoff |

## Privacy operations

- **Retention:** candidate data older than `RETENTION_DAYS` (default 30) is deleted by
  `POST /api/maintenance/purge-expired` (also available in Settings). Schedule it with cron or a CI job in a
  real deployment.
- **Deletion on request:** delete the candidate in the UI. This removes the stored file, extracted text,
  evidence, questions, drafts and runs. The audit log keeps only the action and identifiers.
- **Demo data** is marked `is_synthetic`. Seeding is refused when `APP_ENV=production`.

## Backup and rollback

- Database: `docker compose exec db pg_dump -U recruitright recruitright > backup.sql`.
- Migrations: Alembic (`backend/migrations`). Roll back one step with
  `cd backend && uv run alembic downgrade -1`.
- Reset the local demo: `docker compose down -v` (deletes the volumes), or delete `backend/data/`.
