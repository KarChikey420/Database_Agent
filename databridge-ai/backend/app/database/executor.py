from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, datetime, time
from decimal import Decimal
from hashlib import sha256
from math import isfinite
import re
import sqlite3
from time import monotonic, perf_counter
from uuid import UUID

import sqlglot
from sqlglot import exp
from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.exc import SQLAlchemyError, TimeoutError as PoolTimeout

from app.adapters.base import SQLAdapter
from app.database.connection_manager import ConnectionManager
from app.database.metadata import Metadata
from app.database.schema_reader import SchemaReader
from app.models.agent import QueryRequest, QueryResult, Scalar, Validation
from app.models.catalog import Catalog
from app.security.sql import canonicalize, sensitive_name, validate_sql
from app.utils.errors import AppError

SQLITE_FUNCTIONS = frozenset({
    "abs", "avg", "cast", "ceil", "ceiling", "char", "coalesce", "concat", "concat_ws", "count",
    "cume_dist", "date", "datetime", "dense_rank", "exp", "first_value", "floor", "format",
    "glob", "group_concat", "hex", "if", "ifnull", "iif", "instr", "json", "json_array",
    "json_array_length", "json_extract", "json_group_array", "json_group_object", "json_object",
    "json_quote", "json_type", "json_valid", "julianday", "lag", "last_value", "lead", "length",
    "like", "likely", "ln", "log", "lower", "ltrim", "max", "min", "mod", "nth_value",
    "ntile", "nullif", "percent_rank", "pow", "power", "printf", "rank", "replace", "round",
    "row_number", "rtrim", "sign", "sqrt", "strftime", "string_agg", "substr", "substring",
    "sum", "time", "timediff", "total", "trim", "typeof", "unicode", "unixepoch", "unlikely", "upper",
})
CORRECTABLE = frozenset({"1", "1054", "1064", "1146", "207", "208", "42000", "42601", "42703", "42P01", "42S02", "42S22"})
TIMED_OUT = frozenset({"9", "3024", "57014", "HYT00", "HYT01", "S1T00"})


class QueryFailure(AppError):
    def __init__(self, status: int, code: str, message: str, retryable: bool = False):
        super().__init__(status, code, message)
        self.retryable = retryable


def query_failure(error: SQLAlchemyError) -> QueryFailure:
    original = getattr(error, "orig", None)
    first = original.args[0] if original and original.args else ""
    code = str(getattr(original, "sqlstate", None) or getattr(original, "sqlite_errorcode", None) or first)
    if code in TIMED_OUT or isinstance(error, PoolTimeout):
        return QueryFailure(504, "query_timeout", "The query or database connection timed out.")
    if code in CORRECTABLE:
        return QueryFailure(422, "query_rejected", "The database rejected the query syntax or referenced objects.", True)
    return QueryFailure(502, "query_failed", "The database could not complete the query. Check access and availability.")


def json_value(value: object) -> Scalar:
    if value is None or isinstance(value, (bool, int)):
        return value
    if isinstance(value, float):
        return value if isfinite(value) else None
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, (str, Decimal, UUID)):
        text_value = str(value)
    elif isinstance(value, bytes):
        return f"[binary, {len(value)} bytes]"
    else:
        return "[structured value]"
    return text_value if len(text_value) <= 4000 else text_value[:3999] + "…"


class SQLiteGuard:
    def __init__(self, adapter: SQLAdapter, catalog: Catalog):
        self.allowed = {(table.schema_name.casefold(), table.name.casefold()) for table in catalog.tables}
        self.masks = {value.casefold() for value in adapter.spec.masked_columns}
        self.deadline = monotonic() + adapter.timeout
        self.sensitive = False

    def authorize(self, action: int, argument: str | None, other: str | None,
                  database: str | None, source: str | None) -> int:
        if action in {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_RECURSIVE}:
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_FUNCTION and (other or "").casefold() in SQLITE_FUNCTIONS:
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_READ:
            schema, table = (database or "main").casefold(), (argument or "").casefold()
            if (schema, table) in self.allowed:
                column = (other or "").casefold()
                if sensitive_name(column, self.masks) or f"{schema}.{table}.{column}" in self.masks:
                    self.sensitive = True
                return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY


@contextmanager
def guarded_connection(adapter: SQLAdapter, catalog: Catalog) -> Iterator[tuple[Connection, SQLiteGuard | None]]:
    with adapter.engine.connect() as connection:
        if adapter.dialect != "sqlite":
            yield connection, None
            return
        driver = connection.connection.driver_connection
        guard = SQLiteGuard(adapter, catalog)
        driver.set_authorizer(guard.authorize)
        driver.set_progress_handler(lambda: int(monotonic() >= guard.deadline), 500)
        try:
            yield connection, guard
        finally:
            driver.set_progress_handler(None, 0)
            driver.set_authorizer(None)


def bound_statement(sql: str, parameters: dict[str, Scalar], dialect: str):
    # SQLAlchemy recognizes :names inside literal strings. Escape those token spans before binding.
    for token in reversed(sqlglot.tokenize(sql, read=dialect)):
        kind = token.token_type.name
        if kind not in {"STRING", "IDENTIFIER"} and not kind.endswith("_STRING"):
            continue
        start, end = token.start, token.end + 1
        escaped = re.sub(r":([\w$]+)", r"\\:\1", sql[start:end])
        sql = sql[:start] + escaped + sql[end:]
    statement = text(sql)
    if set(statement.compile().params) != set(parameters):
        raise QueryFailure(422, "bindings_invalid", "The SQL contains unsupported or missing parameter bindings.")
    if any(isinstance(value, str) and len(value) > 16000 or isinstance(value, float) and not isfinite(value)
           for value in parameters.values()):
        raise QueryFailure(422, "bindings_invalid", "A parameter is too large or outside the supported range.")
    return statement


def capped_sql(sql: str, dialect: str, cap: int) -> str:
    tree = sqlglot.parse_one(sql, read=dialect)
    if dialect == "tsql" and isinstance(tree, exp.SetOperation):
        return sql
    limit = tree.args.get("limit")
    if limit is not None:
        expression = limit.expression
        if limit.args.get("limit_options") or not isinstance(expression, (exp.Literal, exp.Neg)):
            return sql
        if isinstance(expression, exp.Literal) and (not expression.is_int or int(expression.this) <= cap):
            return sql
    tree.limit(cap, copy=False)
    for placeholder in tree.find_all(exp.Placeholder):
        placeholder.replace(exp.Var(this=f":{placeholder.name}"))
    return canonicalize(tree, dialect)


class Executor:
    def __init__(self, metadata: Metadata, connections: ConnectionManager, schema: SchemaReader, max_rows: int):
        self.metadata = metadata
        self.connections = connections
        self.schema = schema
        self.max_rows = max_rows

    def audit(self, owner: str, connection_id: str, operation: str, outcome: str, statement: str,
              elapsed_ms: int | None = None, row_count: int | None = None) -> None:
        with self.metadata.transaction() as db:
            db.execute(
                "INSERT INTO audit (owner, connection_id, operation, outcome, statement_hash, elapsed_ms, row_count) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (owner, connection_id, operation, outcome, sha256(statement.encode()).hexdigest(), elapsed_ms, row_count),
            )

    def validated(self, owner: str, request: QueryRequest, operation: str) -> tuple[SQLAdapter, Catalog, Validation]:
        adapter = self.connections.adapter(owner, request.connection_id)
        catalog = self.schema.get(owner, request.connection_id)
        checked = validate_sql(request.sql, request.parameters, catalog, adapter.dialect, adapter.spec.masked_columns)
        if not checked.valid or checked.kind != "read":
            self.audit(owner, request.connection_id, operation, "blocked", request.sql)
            message = " ".join(checked.errors) or "Only validated read statements can be executed."
            raise QueryFailure(422, "sql_blocked", message, True)
        return adapter, catalog, checked

    def execute_read_query(self, owner: str, request: QueryRequest) -> QueryResult:
        operation = "read"
        adapter, catalog, checked = self.validated(owner, request, operation)
        start = perf_counter()
        self.audit(owner, request.connection_id, operation, "started", checked.sql)
        try:
            with guarded_connection(adapter, catalog) as (connection, guard):
                if adapter.dialect in {"postgres", "mysql"}:
                    connection = connection.execution_options(stream_results=True)
                sql = capped_sql(checked.sql, adapter.dialect, self.max_rows + 1)
                statement = bound_statement(sql, request.parameters, adapter.dialect)
                result = connection.execute(statement, request.parameters)
                with result:
                    columns = list(result.keys())
                    fetched = result.fetchmany(self.max_rows + 1)
                sensitive = checked.sensitive or (guard is not None and guard.sensitive)
                masked = [sensitive or sensitive_name(name, ()) for name in columns]
                rows = [
                    ["[redacted]" if mask and value is not None else json_value(value)
                     for mask, value in zip(masked, row, strict=True)]
                    for row in fetched[:self.max_rows]
                ]
        except SQLAlchemyError as error:
            failure = query_failure(error)
            self.audit(owner, request.connection_id, operation, failure.code, checked.sql,
                       round((perf_counter() - start) * 1000))
            raise failure from None
        except QueryFailure as error:
            self.audit(owner, request.connection_id, operation, error.code, checked.sql)
            raise
        elapsed = round((perf_counter() - start) * 1000)
        self.audit(owner, request.connection_id, operation, "success", checked.sql, elapsed, len(rows))
        return QueryResult(columns=columns, rows=rows, row_count=len(rows), elapsed_ms=elapsed,
                           truncated=len(fetched) > self.max_rows, masked=any(masked))

    def get_sample_data(self, owner: str, connection_id: str, key: str, rows: int) -> QueryResult:
        adapter = self.connections.adapter(owner, connection_id)
        source = self.schema.get(owner, connection_id).table(key)
        target = f"{adapter.quote(source.schema_name)}.{adapter.quote(source.name)}"
        columns = ", ".join(adapter.quote(column.name) for column in source.columns
                            if not sensitive_name(column.name, {name.casefold() for name in adapter.spec.masked_columns})
                            and f"{source.key}.{column.name}".casefold() not in
                            {name.casefold() for name in adapter.spec.masked_columns})
        if not columns:
            raise AppError(422, "sample_unavailable", "This object has no unmasked sample columns.")
        limit = min(max(rows, 1), self.max_rows, 100)
        sql = f"SELECT TOP ({limit}) {columns} FROM {target}" if adapter.dialect == "tsql" else (
            f"SELECT {columns} FROM {target} LIMIT {limit}"
        )
        return self.execute_read_query(owner, QueryRequest(connection_id=connection_id, sql=sql))
