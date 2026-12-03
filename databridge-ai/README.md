# DataBridge AI

DataBridge AI connects a React workspace to SQLite, PostgreSQL, MySQL and SQL Server through FastAPI. Its LangGraph agent retrieves relevant schema metadata, generates dialect-specific SQL, validates it, and executes authorized reads. You can also browse a schema, run SQL directly, inspect estimated plans, and export masked results.

## Run locally on Windows

Use Python 3.12 and Node.js 22.12 or newer. Start in the `databridge-ai` directory.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
.\.venv\Scripts\python.exe scripts\setup_local.py
Set-Location backend
..\.venv\Scripts\python.exe -m app.utils.create_user admin
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In a second terminal, start the UI.

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev -- --host 127.0.0.1
```

Open [the workspace](http://localhost:5173) and sign in with the account you created. Add a SQLite connection and enter `demo.db` as the database file. Use **Test connection** and then **Save connection**. The database has synthetic customers, products, orders and order items. Start with this query in the SQL editor.

```sql
SELECT SUM(quantity * unit_price) AS revenue
FROM main.order_items
```

It returns one row with revenue of 241. Schema browsing, query execution, optimization, exports and Explorer mode work with the seeded database. To use natural-language generation, set `LLM_PROVIDER`, `LLM_MODEL` and the matching key in `.env`, then restart FastAPI. Choose a model that supports function calling. For example, ask “What is the completed order revenue by customer?” or choose **Generate SQL** to review the query first.

On Linux or macOS, use `python3.12 -m venv .venv`, `.venv/bin/python` and `npm` for the equivalent commands. Install Microsoft ODBC Driver 18 when using SQL Server outside Docker.

## Use Mistral

Set these values in the project's local `.env` and restart FastAPI. Create the API key in [Mistral Studio](https://docs.mistral.ai/inference/quickstarts/send-your-first-request).

```dotenv
LLM_PROVIDER=mistral
LLM_MODEL=mistral-small-latest
MISTRAL_API_KEY=
```

## Use SambaNova

Set these values in the local `.env` and restart FastAPI. Get your API key from the [SambaCloud dashboard](https://cloud.sambanova.ai/dashboard).

```dotenv
LLM_PROVIDER=sambanova
LLM_MODEL=gpt-oss-120b
LLM_API_KEY=
```

SambaNova uses `SAMBANOVA_API_KEY` when set and falls back to `LLM_API_KEY`.

## Configuration

| Setting | Purpose |
| --- | --- |
| `SECRET_KEY`, `ENCRYPTION_KEY` | JWT signing and Fernet credential encryption. The local setup script generates both. |
| `LLM_PROVIDER`, `LLM_MODEL` | Select OpenAI, Gemini, Mistral or SambaNova and a model that supports function calling. |
| `OPENAI_API_KEY`, `GOOGLE_API_KEY`, `MISTRAL_API_KEY`, `SAMBANOVA_API_KEY` | Set only the key for the configured provider. |
| `ALLOWED_DATABASE_HOSTS` | Comma-separated, operator-approved server addresses. Empty permits SQLite only. |
| `SQLITE_ROOT` | Read-only SQLite connection paths resolve inside this directory. |
| `ENABLE_SEMANTIC_SEARCH`, `EMBEDDING_MODEL`, `CHROMA_PATH` | Metadata-only vector search, local model and persistent index location. |
| `REDIS_URL` | Redis for catalog caching and rate limits. The process uses a bounded memory fallback when Redis is unavailable. |
| `MAX_QUERY_ROWS`, `QUERY_TIMEOUT_SECONDS`, `MAX_AGENT_RETRIES` | Bound query results, execution time and correction attempts. |

Network connections accept connection fields or a SQLAlchemy-style URL for the selected engine. Put TLS settings in the separate TLS field. Production server connections require certificate verification. Configure each database account with SELECT access to the required objects. Keep the allowed hosts and database permissions under operator control.

The first semantic indexing request may fetch the configured embedding model from Hugging Face. Set `ENABLE_SEMANTIC_SEARCH=false` for lexical-only operation, or point `EMBEDDING_MODEL` to an installed local model. Chroma stores discovered identifiers and types without sample records or comments. Agent prompts include retrieved identifiers, types, relationships and conversation context. Query results stay outside model calls and saved conversations. Use the model integration only with metadata approved for that provider.

## Docker Compose

Generate `.env` using the setup script, then run from the project root.

```sh
docker compose up --build -d
docker compose exec backend python -m app.utils.create_user admin
docker compose exec backend python /app/scripts/seed_demo.py /app/state/targets/demo.db
```

Open [the Compose workspace](http://localhost:8080). Compose binds the frontend to loopback and keeps backend and Redis on its internal network. Before exposing it, configure HTTPS, network egress restrictions, a private Redis endpoint, strong keys and explicit CORS origins. With embedded Chroma and SQLite metadata, operate a single backend process.

## Tests and project notes

- The [implementation plan](IMPLEMENTATION_PLAN.md) records the verification status.
- [Testing](docs/testing.md) describes the backend suite, browser smoke test and optional network database test environments.
- [Architecture and limits](docs/architecture.md) describes the execution boundaries, adapters and extension paths.
- FastAPI's [OpenAPI documentation](http://127.0.0.1:8000/docs) is available when running the backend locally.
