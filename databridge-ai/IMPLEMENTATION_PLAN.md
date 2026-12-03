# DataBridge AI implementation plan

Run phases in order. Keep the application startable and run each phase's checks before building on it.

| Phase | Deliverable | Verification |
| --- | --- | --- |
| 1 | Configuration, authentication, metadata SQLite, health, API errors | Configuration and authenticated API tests |
| 2 | Encrypted connection management and live schema catalogs for SQLite, PostgreSQL, MySQL and SQL Server | Seeded SQLite tests and opt-in server suites |
| 3 | Structured LangChain providers, LangGraph workflow, permission-aware SQLGlot validation and correction | Deterministic model evaluations in four dialects |
| 4 | Sentence Transformer embeddings, Chroma, Redis fallback, hybrid retrieval and relationships | Retrieval, refresh and isolation tests |
| 5 | Read-only execution, timeouts, bounded results, redaction, audit and rate limiting | Security and execution regression suite |
| 6 | React workspace with connections, explorer, chat, SQL, results, history, relationships and settings | Type-check, build and local integration |
| 7 | Query plans and optimization, persistent memory, scripts, SAP B1 vocabulary and exports | API and SQL result tests |
| 8 | Docker Compose, setup guide and deployment verification | Full test run, seeded local smoke and available infrastructure checks |

## Implementation checklist

- [x] Inspect the workspace and requirements.
- [x] Phase 1 foundation and authentication.
- [x] Phase 2 connectivity and schema discovery.
- [x] Phase 3 typed graph, model providers and validation.
- [x] Phase 4 indexed metadata retrieval.
- [x] Phase 5 guarded read execution and auditing.
- [x] Phase 6 frontend.
- [x] Phase 7 advanced features.
- [x] Phase 8 deployment files, setup guide and local verification.

## Scope and verification

Phase 1 database targets are SQLite, PostgreSQL, MySQL and SQL Server. Future adapters are extension points. MongoDB requires a separate document contract. Developer mode generates scripts. Execution always uses read-only credentials and supports one validated read statement.

Use synthetic SQLite data for the local demo. Record executed checks and external prerequisites in this file before marking work verified. Live model calls require a configured key. Live database suites require local test infrastructure.


## Verification log

- Phase 1. Python 3.12.10, `python -m pytest -q` returned 2 passed.


- Phase 2. SQLite catalog, version, policy and isolation checks included in 8 passing tests. External engines await integration infrastructure.


- Phase 3. 21 tests passed, including SQLGlot fixtures for all supported dialects and a deterministic LangGraph correction.
- Phase 4. 23 tests passed. Embedded Chroma and cache fallback were exercised with deterministic embedding fixtures.
- Phase 5. 27 tests passed after preserving native SQLite recursive CTE column lists. Verified real joins, bind parameters, masking, limits, cancellation and audit.
- Phase 6. TypeScript and Vite production build passed. Browser integration is part of final verification.
- Phase 7. 30 backend tests passed, including conversation persistence, SSE, plan compilation, an equivalent SQLite rewrite and spreadsheet export.
- Phase 8 browser smoke. Headless Chrome passed its full seeded SQLite workflow. The MiniLM model also returned two 384-dimensional embeddings for synthetic metadata.


- Final verification. The full backend suite returned 37 passed and 3 skipped. Dependency checks and Compose YAML parsing passed. TypeScript and Vite built successfully, and the Chrome SQLite smoke test passed.
- Mistral. Added and pinned the native LangChain integration. The local demo selects `mistral-small-latest`. A simulated Mistral HTTP reply drove LangGraph through a real bound SQLite query and returned the expected result.

## Live verification prerequisites

The PostgreSQL, MySQL and SQL Server suites require their local test URLs. Live provider calls require the chosen API key. Docker image builds require a Docker installation. The setup and test guides describe these checks.


## Mistral billing troubleshooting

A synthetic request with the configured provider returned HTTP 402. The chat stream now reports an actionable billing message and keeps the upstream response private. The regression suite returned 38 passed and 3 skipped. The direct SQLite ranking query returned Northwind Studio with 177 in completed order value on the demo seed.


## SambaNova provider

The local demo selects SambaNova with `gpt-oss-120b`. Its provider-specific field takes precedence and `LLM_API_KEY` also works for SambaNova. The full suite passed with 40 tests and 3 skipped after adding the provider. Six focused tests passed after adding the alternative key name and billing-error handling. A synthetic live request using `LLM_API_KEY` reached SambaNova and returned HTTP 402 Payment Required. Live generation depends on the SambaCloud account accepting requests.


## Gemini structured replies

Gemini 3.5 Flash-Lite now requires the named response function for query plans and SQL drafts. A live streaming chat on the temporary demo database asked for clarification on an ambiguous maximum and returned 241 for a specified order-item total. The backend suite returned 43 passed and 3 skipped.
