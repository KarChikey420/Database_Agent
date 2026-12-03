# Testing DataBridge AI

From the project root, install `backend/requirements-dev.txt` into the Python 3.12 environment. Run the backend suite from `backend`.

```powershell
..\.venv\Scripts\python.exe -m pytest -q --tb=short
```

The suite creates disposable SQLite databases, checks results against known values, and supplies deterministic structured model responses. Chroma tests use real collections with fixture embeddings. Server integration tests skip when their connection URL is absent.

## Browser smoke test

Run from `frontend` with ports 8000 and 5173 free. The test starts a temporary FastAPI database and seeds it with the demo data. It verifies sign-in, connection testing, schema browsing, actual SQL rows, CSV download, relationships, Explorer chat and history.

```powershell
npm.cmd ci
npx.cmd playwright install chromium
npx.cmd playwright test
```

If Chrome is already installed, set `DATABRIDGE_BROWSER=chrome` and run the test without downloading Chromium. Set `DATABRIDGE_PYTHON` if the Python executable is outside the project's `.venv`.

## PostgreSQL and MySQL

Use local, disposable database instances. Set unique test-only values for `TEST_POSTGRES_ADMIN_PASSWORD` and `TEST_MYSQL_ADMIN_PASSWORD` in your shell, then start the targets.

```sh
docker compose -f docker-compose.integration.yml up -d postgres mysql
```

In each database, use its administrator client to select `databridge_test` and apply this schema. Test credentials should have SELECT permission on `bridge_fixture`.

```sql
CREATE TABLE bridge_fixture (id INT NOT NULL PRIMARY KEY, amount INT NOT NULL);
INSERT INTO bridge_fixture (id, amount) VALUES (1, 42);
```

For PostgreSQL, create a login role with a fresh password, grant USAGE on `public` and SELECT on `public.bridge_fixture`. For MySQL, create a login user and grant SELECT on `databridge_test.bridge_fixture`. Set `TEST_POSTGRES_URL` and `TEST_MYSQL_URL` to URLs using those credentials. URL-encode special characters in credentials.

| Target | Sample URL using placeholders |
| --- | --- |
| PostgreSQL | `postgresql://reader:TEST_PASSWORD@127.0.0.1:55432/databridge_test` |
| MySQL | `mysql://reader:TEST_PASSWORD@127.0.0.1:53306/databridge_test` |

From `backend` run `python -m pytest -q tests/test_server_integration.py` in the virtual environment. Each configured case tests rejected credentials, live reflection, and parameterized read execution against the seeded result.

## SQL Server

Use an x86-64 host with a supported SQL Server 2022 Developer container and at least 2 GB of memory available to it. Install Microsoft ODBC Driver 18 on the machine running the Python tests. Set a strong test-only `TEST_MSSQL_ADMIN_PASSWORD` and start the profile.

```sh
docker compose -f docker-compose.integration.yml --profile sqlserver up -d sqlserver
```

Use the administrator client to create `databridge_test`, switch to it and create `dbo.bridge_fixture` with the same schema and row. Create a SQL login with a fresh password, map it to a user in the database and grant SELECT on `dbo.bridge_fixture`. Set `TEST_MSSQL_URL=mssql://reader:TEST_PASSWORD@127.0.0.1:51433/databridge_test` and run the same integration suite.

## Live model smoke

Configure one provider in `.env` and start the local UI against the seeded SQLite database. Run the question “What is the completed order revenue by customer?” in Read mode. Check the result against `Northwind Studio = 177` and `Orbit Works = 40`. Repeat with any other configured provider. Mistral uses `LLM_PROVIDER=mistral` and `MISTRAL_API_KEY`.
