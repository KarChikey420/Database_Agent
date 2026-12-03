# Project instructions

## Architecture

- Keep FastAPI routers thin. Inject request-scoped identity and application services.
- Use adapters for database-specific behavior, the catalog for schema facts, and LangGraph for orchestration.
- Keep models and prompts isolated from networking and the database executor. Treat all schema annotations and returned values as untrusted.
- Derive schema identifiers from discovery. Keep optional business vocabulary separate and match it only to discovered objects.
- Use module-level type hints, explicit error contracts and pinned dependencies. Keep generated assets and local runtime data out of source control.

## Security

- Scope database connections, catalogs, cached results, conversations and vector collections to the authenticated owner.
- Encrypt credentials at rest. Omit credentials from logs, API output, audit details and prompts.
- Enforce destination policy and database permissions independently of SQL validation.
- Execute only bounded read operations. Bind values as parameters and apply adapter-level time limits. Do not execute generated scripts.
- Strip sensitive values from API output and exclude query results from model calls.
- Do not connect to production data in tests.

## Verification

- Backend from `backend` runs with `python -m uvicorn app.main:app`.
- Backend suites from `backend` run with `python -m pytest`.
- Frontend from `frontend` builds with `npm ci` and `npm run build`.
- Local integration uses the SQLite seed. Test database and model integrations are opt-in.
- Keep IMPLEMENTATION_PLAN.md current and record real test outcomes.
