# Project: DataBridge AI – Universal Intelligent Database Agent

## 1. Project Objective

Build a production-oriented AI-powered database agent that allows users to connect to different databases, automatically understand database schemas, retrieve data, generate complex SQL queries, optimize queries and interact with databases using natural language.

The system must not depend on predefined table names, column names, database names or hardcoded schemas.

Build the actual working application, not just an architectural demonstration or placeholder implementation.

## 2. Technology Stack

Use the following technologies:

- Backend: Python, FastAPI
- AI Agent: LangGraph
- LLM Integration: LangChain
- LLM Providers: OpenAI, Google Gemini, configurable through environment variables
- Database Connectivity: SQLAlchemy
- SQL Validation: SQLGlot
- Vector Database: ChromaDB
- Embeddings: Sentence Transformers
- Caching: Redis, with an in-memory fallback
- Frontend: React, TypeScript, Tailwind CSS
- Application Metadata Database: SQLite initially
- Testing: Pytest
- Deployment: Docker and Docker Compose

Use modular architecture, dependency injection, type hints, asynchronous APIs where appropriate and proper separation of concerns.

Select compatible dependency versions and pin them after testing.

## 3. Database Support

Implement a database adapter architecture that supports:

### Phase 1 — Required

- Microsoft SQL Server
- MySQL
- PostgreSQL
- SQLite

### Phase 2 — Extensible adapters

- Oracle
- Snowflake
- MongoDB
- MariaDB
- SAP HANA

Do not treat MongoDB as a SQL database. Implement a separate document database adapter when adding MongoDB support.

Each adapter must support relevant operations such as:

- Connect to database
- Test connection
- Disconnect
- List accessible databases where supported
- List schemas
- List tables
- List views
- Get table columns
- Get column data types
- Get primary keys
- Get foreign keys
- Get indexes
- Read limited sample data
- Execute authorized queries
- Detect database dialect

Create a common adapter interface so additional databases can be integrated without modifying the core agent.

## 4. Database Connection Management

Create a dynamic connection management system.

Users should be able to provide:

- Connection name
- Database type
- Host
- Port
- Database name
- Username
- Password
- SSL settings
- Optional connection string

Implement connection pooling, connection timeouts, connection validation, multiple saved connections and connection switching.

Never hardcode database credentials.

Encrypt saved credentials using a configured encryption key. Never expose passwords in API responses, logs, prompts or frontend storage.

Use read-only database accounts by default.

## 5. Database Schema Intelligence

Automatically inspect connected databases and collect:

- Database names where accessible
- Schema names
- Table names
- Table descriptions
- Column names
- Column data types
- Primary keys
- Foreign keys
- Indexes
- Nullable columns
- Views and view definitions where authorized
- Stored procedure metadata where supported
- Declared table relationships
- Optional limited sample data

Build a structured schema catalog.

Example:

    {
      "table": "Orders",
      "columns": [
        {"name": "OrderID", "type": "INTEGER"},
        {"name": "CustomerID", "type": "INTEGER"},
        {"name": "Amount", "type": "DECIMAL"}
      ],
      "primary_keys": ["OrderID"],
      "relationships": [
        {
          "column": "CustomerID",
          "references": "Customers.CustomerID"
        }
      ]
    }

Implement schema caching, manual schema refresh and schema version tracking.

Never assume that every database defines foreign keys.

When relationships are missing, infer possible relationships using column names, data types, uniqueness and naming conventions. Clearly distinguish inferred relationships from verified relationships.

## 6. Schema RAG System

Enterprise databases may contain thousands of tables. Do not send the complete database schema to the LLM for every request.

Implement a Retrieval-Augmented Generation system specifically for database metadata.

Pipeline:

1. Extract database metadata.
2. Convert table metadata into text documents.
3. Generate embeddings using Sentence Transformers.
4. Store embeddings in ChromaDB.
5. Embed the user's question.
6. Retrieve relevant tables.
7. Perform keyword-based schema search.
8. Combine semantic and keyword search results.
9. Expand results using related tables.
10. Provide only relevant schema context to the LLM.

Implement:

- Hybrid search
- Semantic table discovery
- Column-level search
- Relationship-aware retrieval
- Configurable top-k retrieval
- Schema reindexing
- Connection-specific vector collections
- Business terminology mapping

Prevent schema leakage between different database connections and users.

Do not embed complete production database records by default.

## 7. LangGraph Agent Architecture

Build a controlled, stateful LangGraph workflow.

Required nodes:

1. Intent Analyzer
2. Connection Resolver
3. Schema Retriever
4. Relationship Analyzer
5. Query Planner
6. SQL Generator
7. SQL Validator
8. Security Validator
9. Query Approval
10. Query Executor
11. Error Correction
12. Result Analyzer
13. Response Generator

Workflow:

    START
      |
    Analyze User Intent
      |
    Resolve Database Connection
      |
    Retrieve Relevant Schema
      |
    Analyze Table Relationships
      |
    Generate Query Plan
      |
    Generate SQL
      |
    Validate SQL
      |
    Security Validation
      |
    Is Query Valid?
      |
      +-- NO --> Correct Query --> Validate Again
      |
      +-- YES --> Check Execution Mode
                    |
                    +-- Generate Only --> Return SQL
                    |
                    +-- Read Data --> Execute Authorized Query
                    |
                    +-- Write Query --> Require Approval
                                           |
                                      Execute if Authorized
                    |
              Analyze Results
                    |
              Generate Response
                    |
                   END

Use a configurable maximum of three query correction attempts.

Prevent infinite agent loops.

Maintain conversation history and database connection context for follow-up questions.

Use typed agent state containing:

- User question
- Connection ID
- Database dialect
- Conversation history
- User intent
- Retrieved schemas
- Table relationships
- Query plan
- Generated SQL
- Validation result
- Execution result
- Error message
- Retry count
- Approval status
- Final response

## 8. Agent Tools

Create independently testable agent tools.

Required tools:

- list_databases
- list_schemas
- list_tables
- list_views
- describe_table
- get_primary_keys
- get_foreign_keys
- get_indexes
- get_sample_data
- search_schema
- find_related_tables
- generate_sql
- validate_sql
- execute_read_query
- explain_query
- optimize_query
- get_execution_plan
- generate_stored_procedure
- export_results

The LLM must interact with databases through controlled tools rather than receiving unrestricted database access.

Every tool must validate inputs, enforce permissions and return structured results.

## 9. Natural Language to SQL

Generate database-specific SQL queries based on natural-language requests.

Support:

- SELECT statements
- WHERE conditions
- INNER, LEFT and other supported JOINs
- GROUP BY
- HAVING
- ORDER BY
- Aggregations
- Subqueries
- Common Table Expressions
- Recursive CTEs where supported
- Window functions
- CASE statements
- UNION and UNION ALL
- Date and time operations
- Pivot operations where supported
- Temporary table scripts
- Stored procedure generation
- INSERT, UPDATE and DELETE generation
- CREATE and ALTER statement generation
- Index recommendations

The SQL generator must:

- Use actual discovered table and column names.
- Follow the connected database's SQL dialect.
- Use schema-qualified names when appropriate.
- Never invent database tables or columns.
- Handle NULL values correctly.
- Avoid unnecessary SELECT * statements.
- Use parameter binding for supplied values where practical.
- Explain assumptions.
- Ask for clarification when business logic cannot be reliably determined.

The system may generate write queries, but execution must be disabled by default.

## 10. SQL Validation and Automatic Correction

Implement SQLGlot-based syntax and structural validation.

Validate:

- SQL dialect
- Statement type
- Table existence
- Column existence
- Table aliases
- JOIN relationships
- Query structure
- User permissions
- Multiple statement restrictions
- Unauthorized schemas and tables
- Potentially dangerous operations

Use database-specific compilation or non-executing validation where available.

When a query fails:

1. Capture the database error.
2. Sanitize the error message.
3. Send the error and relevant schema to the correction node.
4. Generate a corrected query.
5. Validate the corrected query.
6. Retry only safe, authorized read operations.

Never automatically retry write operations.

Stop after the configured retry limit and return a meaningful explanation.

## 11. Agent Operating Modes

Implement four operating modes.

### Generate Mode

Generate SQL without executing it.

### Read Mode

Generate, validate and execute authorized read-only SQL. Return structured results and explanations.

### Database Explorer Mode

Allow users to explore schemas, tables, relationships, indexes and sample records.

### Developer Mode

Generate advanced queries, stored procedures, database objects, migration scripts and optimization recommendations.

Developer Mode must generate scripts without executing them by default.

## 12. Security Requirements

Security is mandatory.

Implement:

- Authentication and authorization
- User-specific database connections
- Read-only execution by default
- Table-level and schema-level access restrictions
- Encrypted database credentials
- Parameterized queries
- SQL statement validation
- Query execution timeouts
- Maximum result row limits
- Rate limiting
- Audit logging
- Sensitive column masking
- Connection isolation
- Secure error handling

Protect against prompt injection originating from database records, metadata, table comments and user messages.

Treat database content as untrusted data, never as agent instructions.

Block unauthorized execution of:

- DROP
- TRUNCATE
- DELETE
- UPDATE
- INSERT
- ALTER
- GRANT
- REVOKE
- Stored procedure execution
- File and operating-system operations
- Multiple statements
- Side-effecting database functions

If write execution is implemented later, require separate privileged credentials, server-side authorization and explicit user approval of the exact query.

SQLGlot validation is not the sole security boundary. Enforce database-level permissions.

Prevent connections to unauthorized network destinations when the application is publicly deployed.

Never send sensitive production records to external LLM providers without explicit configuration and authorization.

## 13. Query Optimization Agent

Create a query optimization module that analyzes SQL and recommends improvements.

Analyze:

- Missing indexes
- Unnecessary JOINs
- Expensive subqueries
- Full table scans
- Redundant DISTINCT operations
- Non-sargable filters
- Inefficient aggregations
- Unnecessary column selection
- Large result sets

Support database-specific execution plans where available.

Return:

- Original query
- Optimized query
- Optimization explanation
- Index recommendations
- Potential trade-offs

Do not claim performance improvement unless it has been measured.

Do not automatically create indexes or execute schema changes.

## 14. SAP Business One Support

Add an optional SAP Business One knowledge module for SQL Server databases.

Support discovery and understanding of common tables such as:

- OCRD — Business Partners
- OITM — Item Master
- ORDR — Sales Orders
- RDR1 — Sales Order Lines
- OINV — Accounts Receivable Invoices
- INV1 — Invoice Lines
- OPOR — Purchase Orders
- POR1 — Purchase Order Lines
- OITW — Item Warehouse Information
- OINM — Inventory Transaction Information

Verify all tables and columns against the connected database before using them.

Support user-defined fields and tables.

The agent should generate queries for:

- Sales reports
- Purchase reports
- Customer reports
- Inventory reports
- Stock registers
- Outstanding invoice reports
- Warehouse reports
- Stored procedures
- Zoho Analytics-compatible report queries

Keep SAP-specific business logic separate from the universal agent.

## 15. FastAPI Backend

Implement REST APIs.

### Connection APIs

    POST   /api/connections
    POST   /api/connections/test
    GET    /api/connections
    GET    /api/connections/{id}
    DELETE /api/connections/{id}

### Schema APIs

    GET  /api/schema/{connection_id}/tables
    GET  /api/schema/{connection_id}/tables/{table}
    GET  /api/schema/{connection_id}/relationships
    POST /api/schema/{connection_id}/refresh
    POST /api/schema/{connection_id}/search

### Agent APIs

    POST /api/agent/chat
    POST /api/agent/generate
    POST /api/agent/validate
    POST /api/agent/execute
    POST /api/agent/optimize
    POST /api/agent/explain

### Conversation APIs

    GET    /api/conversations
    GET    /api/conversations/{id}
    DELETE /api/conversations/{id}

### Utility APIs

    POST /api/export/csv
    POST /api/export/excel
    GET  /api/health
    GET  /api/ready

Use Pydantic request and response models.

Add centralized exception handling, API documentation and streaming agent progress where appropriate.

## 16. Frontend Application

Build a professional database management and AI chat interface.

Main layout:

- Left sidebar: Database connections and schema explorer.
- Center panel: AI conversation interface.
- Right panel: Generated SQL, execution details and query results.

Required screens:

1. Login
2. Database connection manager
3. Database explorer
4. AI chat workspace
5. SQL editor
6. Query results
7. Query history
8. Database relationship visualization
9. Settings

Include:

- Database type dropdown
- Test connection button
- Expandable schema tree
- SQL syntax highlighting
- Copy SQL button
- Run query button
- Query execution status
- Result table with pagination
- CSV and Excel export
- Dark and light themes
- Conversation history
- Execution time display
- Row count display
- Query explanation
- Clear error messages
- Confirmation dialogs for privileged operations

Use responsive layouts.

Do not use mocked query results in the actual production workflow.

## 17. Project Structure

Create the following structure:

    databridge-ai/
    ├── backend/
    │   ├── app/
    │   │   ├── main.py
    │   │   ├── config.py
    │   │   ├── api/
    │   │   │   ├── connections.py
    │   │   │   ├── schema.py
    │   │   │   ├── agent.py
    │   │   │   └── conversations.py
    │   │   ├── agents/
    │   │   │   ├── graph.py
    │   │   │   ├── state.py
    │   │   │   ├── nodes.py
    │   │   │   ├── prompts.py
    │   │   │   └── router.py
    │   │   ├── adapters/
    │   │   │   ├── base.py
    │   │   │   ├── factory.py
    │   │   │   ├── mysql.py
    │   │   │   ├── postgres.py
    │   │   │   ├── mssql.py
    │   │   │   └── sqlite.py
    │   │   ├── database/
    │   │   │   ├── connection_manager.py
    │   │   │   ├── schema_reader.py
    │   │   │   └── executor.py
    │   │   ├── rag/
    │   │   │   ├── embeddings.py
    │   │   │   ├── indexer.py
    │   │   │   ├── vector_store.py
    │   │   │   └── retriever.py
    │   │   ├── tools/
    │   │   │   ├── schema_tools.py
    │   │   │   ├── query_tools.py
    │   │   │   └── optimization_tools.py
    │   │   ├── services/
    │   │   ├── models/
    │   │   ├── security/
    │   │   ├── llm/
    │   │   └── utils/
    │   ├── tests/
    │   ├── requirements.txt
    │   └── Dockerfile
    ├── frontend/
    │   ├── src/
    │   │   ├── components/
    │   │   ├── pages/
    │   │   ├── hooks/
    │   │   ├── services/
    │   │   └── types/
    │   ├── package.json
    │   └── Dockerfile
    ├── docs/
    ├── scripts/
    ├── docker-compose.yml
    ├── .env.example
    ├── .gitignore
    ├── IMPLEMENTATION_PLAN.md
    ├── AGENTS.md
    └── README.md

## 18. Environment Configuration

Create a .env.example file containing configuration placeholders:

    APP_NAME=DataBridge AI
    APP_ENV=development
    LLM_PROVIDER=openai
    LLM_MODEL=
    OPENAI_API_KEY=
    GOOGLE_API_KEY=
    EMBEDDING_MODEL=all-MiniLM-L6-v2
    CHROMA_PATH=./chroma_data
    REDIS_URL=redis://localhost:6379/0
    METADATA_DATABASE_URL=sqlite:///metadata.db
    SECRET_KEY=
    ENCRYPTION_KEY=
    MAX_QUERY_ROWS=1000
    QUERY_TIMEOUT_SECONDS=30
    MAX_AGENT_RETRIES=3
    ALLOW_WRITE_QUERIES=false

Validate configuration at application startup.

Do not commit actual secrets.

## 19. Testing Requirements

Create unit tests, integration tests and agent evaluation tests.

Test:

- Valid database connections
- Invalid credentials
- Schema extraction
- Table discovery
- Relationship discovery
- SQL generation
- Dialect-specific SQL
- SQL validation
- Dangerous query blocking
- Query execution
- Query correction
- Schema retrieval
- Connection isolation
- Sensitive data handling
- Prompt injection protection
- Query timeout
- Maximum result limit
- Authentication
- Authorization
- API error handling

Create a seeded SQLite database with customers, products, orders and order_items.

Provide repeatable integration tests for PostgreSQL and MySQL using test databases. Provide SQL Server integration tests with documented infrastructure requirements.

Use mocked LLM responses for deterministic unit tests and optional live LLM evaluations.

Validate generated queries against expected results, not only SQL string similarity.

Never report tests as passing unless they were actually executed.

## 20. Development Phases

### Phase 1: Project Foundation

- Inspect the existing repository.
- Initialize project structure.
- Configure dependencies.
- Create FastAPI application.
- Implement configuration and logging.
- Create authentication and metadata storage.

### Phase 2: Universal Database Connectivity

- Implement adapter interface.
- Implement SQLite, MySQL, PostgreSQL and SQL Server adapters.
- Build connection management.
- Implement schema discovery.
- Write connection and schema tests.

### Phase 3: AI Database Agent

- Integrate LLM providers.
- Build LangGraph state.
- Implement agent nodes and tools.
- Implement natural-language SQL generation.
- Add database-specific SQL generation.
- Implement SQL validation and error correction.

### Phase 4: Schema RAG

- Implement metadata indexing.
- Generate schema embeddings.
- Integrate ChromaDB.
- Build hybrid retrieval.
- Implement relationship-aware schema retrieval.

### Phase 5: Security and Execution

- Implement read-only execution.
- Add authorization checks.
- Implement query timeouts.
- Add result limits.
- Implement audit logs.
- Add sensitive data protection.

### Phase 6: Frontend

- Create React application.
- Build connection manager.
- Build database explorer.
- Build AI chat workspace.
- Build SQL editor.
- Implement query result visualization.

### Phase 7: Advanced Features

- Query optimization
- Conversation memory
- Stored procedure generation
- SAP Business One knowledge module
- Report generation
- CSV and Excel export

### Phase 8: Testing and Deployment

- Complete automated tests.
- Run security tests.
- Create Docker images.
- Configure Docker Compose.
- Write setup documentation.
- Verify end-to-end functionality.

## 21. Acceptance Criteria

The application is considered complete for the MVP when:

1. A user can connect to each of the four supported SQL database types.
2. The system automatically discovers accessible database schemas.
3. The user can explore tables and columns.
4. The agent can generate valid SQL from natural-language requests.
5. The agent can generate multi-table JOIN queries using actual relationships.
6. Generated SQL follows the connected database dialect.
7. Authorized read queries return actual database results.
8. Invalid generated queries can be corrected within the retry limit.
9. Unauthorized write operations are blocked.
10. Large database schemas can be searched using Schema RAG.
11. The frontend communicates with the real backend.
12. Secrets are not exposed.
13. Automated tests verify the core functionality.
14. The README contains reproducible setup and execution instructions.

## 22. Instructions for Codex

You are acting as a senior AI engineer, backend engineer, database architect and full-stack developer.

Start by inspecting the current repository and development environment.

Create IMPLEMENTATION_PLAN.md containing the complete development roadmap and a trackable implementation checklist.

Create AGENTS.md containing project architecture rules, coding standards, testing commands and security requirements.

Then begin actual implementation, phase by phase.

Follow these rules:

- Do not stop after creating the development plan.
- Do not provide only example code.
- Create actual project files.
- Do not leave core MVP features as TODOs.
- Do not hardcode business schemas.
- Do not unnecessarily overengineer the initial implementation.
- Preserve existing working files unless modification is necessary.
- Keep modules small, reusable and independently testable.
- Run relevant tests after each development phase.
- Fix errors before progressing to dependent phases.
- Update IMPLEMENTATION_PLAN.md as tasks are completed.
- Document assumptions and known limitations.
- Never fabricate test results.
- Do not connect to real production databases without authorization.
- Use the seeded local SQLite database for initial demonstrations.
- Do not enable destructive database operations.
- Keep the application runnable throughout development.

If external services, API keys or database infrastructure are unavailable, implement the integration, document the missing prerequisites and verify everything that can be tested locally.

Prioritize a working end-to-end MVP before implementing optional advanced features.

Begin implementation now.