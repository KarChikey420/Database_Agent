# Architecture and operational limits

## Request flow

Authentication resolves a user identity from a signed token. Service-layer ownership checks scope database credentials, cache keys, vector collections, conversations and audits.

Adapters manage SQLAlchemy pools, connection options and dialect-specific metadata. Authorized schema objects are reflected into a versioned SQLite catalog. Search combines keyword and embedding ranks, then expands selected results with declared and inferred relationships. Business vocabulary is keyed by discovered objects. The optional SQL Server SAP Business One vocabulary recognizes common modules and user-defined fields while relying on the catalog for all object names.

LangGraph resolves a connection, retrieves relevant schema context, plans SQL and generates a draft. SQLGlot verifies statement structure and known names. The read policy filters functions and rejects write statements and unsupported forms. The executor revalidates the query, binds named values and applies dialect safeguards. Correctable read errors can return to the model as sanitized error categories. Result summaries, row counts and timings are computed locally.

## Modes

| Mode | Behavior |
| --- | --- |
| Generate SQL | Generate and validate a read query for review. |
| Read | Generate, validate and execute one authorized read. |
| Explore | Search metadata without a model API call. |
| Developer | Generate advanced SQL and draft scripts for external review. |

## Boundaries

- Target databases require least-privilege accounts. Use database permissions to restrict sensitive objects, side-effecting extensions, functions and view definitions. In app policy, restrict visible schemas and tables using exact discovered names.
- SQLite enforces a read-only connection and an authorizer on the actual statement. PostgreSQL and MySQL use read-only sessions. SQL Server uses a guarded single-read path and a read-only database identity provisioned by the operator.
- Name-based masking and explicit masks protect direct and derived values conservatively. If a read consumes a protected column, the result is redacted, including expressions and aliases. For server views, masked output is the default when the sources are opaque to the executor. Use restricted views or accounts for application-specific sensitive data.
- Saved conversations retain questions, replies and SQL without result rows or bound parameter values. Audit stores operation metadata and SQL hashes.
- The validator accepts a supported subset of each engine. SQL Server examples use TOP and PostgreSQL, MySQL and SQLite use LIMIT where appropriate. Developer scripts are drafts, especially for procedural SQL that has no SQLGlot parser coverage. Query-plan availability depends on engine permissions. Optimization advice remains unmeasured until benchmarked.
- Server destinations and SQLite roots are operator configuration. Use an egress firewall for deployments with untrusted users. Treat operator-approved DNS and database servers as trusted infrastructure.
- Additional SQL engines follow the adapter contract. MongoDB requires separate document discovery, validation and execution contracts.

## APIs

Authenticated routes under `/api` cover saved connections, schema refresh/search and samples, agent chat and SSE progress, generation, validation, execution, plans, optimization, conversations and spreadsheet export. `/api/health` checks process liveness and `/api/ready` checks metadata storage. The application exposes typed schemas through FastAPI OpenAPI.
