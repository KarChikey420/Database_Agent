import json
from time import perf_counter

from sqlalchemy.exc import SQLAlchemyError
import sqlglot
from sqlglot import exp

from app.database.executor import Executor, QueryFailure, bound_statement, guarded_connection, json_value, query_failure
from app.models.agent import QueryRequest, QueryResult
from app.models.catalog import Table
from app.models.optimization import Explanation, Optimization
from app.security.sql import canonicalize, find_table, validate_sql

EXPLAIN_PREFIX = {
    "sqlite": "EXPLAIN QUERY PLAN ", "postgres": "EXPLAIN (FORMAT JSON) ", "mysql": "EXPLAIN FORMAT=JSON ",
}


def get_execution_plan(executor: Executor, owner: str, request: QueryRequest) -> Explanation:
    adapter, catalog, checked = executor.validated(owner, request, "explain")
    start = perf_counter()
    executor.audit(owner, request.connection_id, "explain", "started", checked.sql)
    try:
        with guarded_connection(adapter, catalog) as (connection, guard):
            showplan = adapter.dialect == "tsql"
            if showplan:
                connection.exec_driver_sql("SET SHOWPLAN_XML ON").close()
            try:
                statement = bound_statement(EXPLAIN_PREFIX.get(adapter.dialect, "") + checked.sql, request.parameters, adapter.dialect)
                with connection.execute(statement, request.parameters) as cursor:
                    columns = list(cursor.keys())
                    records = cursor.fetchmany(101)
            finally:
                if showplan:
                    try:
                        connection.exec_driver_sql("SET SHOWPLAN_XML OFF").close()
                    except SQLAlchemyError:
                        connection.invalidate()
            masked = checked.sensitive or bool(guard and guard.sensitive)
            rows = [["[redacted]" if masked and value is not None else json_value(json.dumps(value, default=str) if isinstance(value, (dict, list)) else value)
                     for value in row]
                    for row in records[:100]]
    except SQLAlchemyError as error:
        executor.audit(owner, request.connection_id, "explain", "plan_unavailable", checked.sql)
        failure = query_failure(error)
        if failure.code == "query_timeout":
            raise failure from None
        raise QueryFailure(422, "plan_unavailable",
                           "The database could not compile a plan. Check plan permissions and statement support.") from None
    except QueryFailure as error:
        executor.audit(owner, request.connection_id, "explain", error.code, checked.sql)
        raise
    elapsed = round((perf_counter() - start) * 1000)
    executor.audit(owner, request.connection_id, "explain", "success", checked.sql, elapsed, len(rows))
    notes = ["Estimated or structural plan. The query was not executed."]
    if adapter.dialect == "sqlite" and any(any(isinstance(value, str) and "SCAN " in value for value in row) for row in rows):
        notes.append("SQLite reported a scan. Check whether filtering or a selective index can reduce work.")
    return Explanation(dialect=adapter.dialect, notes=notes, plan=QueryResult(
        columns=columns, rows=rows, elapsed_ms=elapsed, row_count=len(rows), truncated=len(records) > 100, masked=masked,
    ))


def explain_query(executor: Executor, owner: str, request: QueryRequest) -> Explanation:
    return get_execution_plan(executor, owner, request)


def filter_columns(where: exp.Expression | None) -> list[exp.Column]:
    if where is None:
        return []
    columns = []
    for predicate in where.find_all(exp.EQ, exp.GT, exp.GTE, exp.LT, exp.LTE, exp.Between, exp.In):
        if isinstance(predicate.this, exp.Column):
            columns.append(predicate.this)
    return columns


def optimize_query(executor: Executor, owner: str, request: QueryRequest) -> Optimization:
    adapter, catalog, checked = executor.validated(owner, request, "optimize")
    tree = sqlglot.parse_one(checked.sql, read=adapter.dialect)
    advice = []
    indexes = []
    candidate = None
    if any(projection.is_star for select in tree.find_all(exp.Select) for projection in select.expressions):
        advice.append("Select only the columns needed by consumers to reduce result width.")
    if tree.args.get("limit") is None and not tree.find(exp.AggFunc):
        advice.append("Use a limit with deterministic ordering when a full result is unnecessary.")
    if len(list(tree.find_all(exp.Join))) > 2:
        advice.append("Review joins for unused inputs and inspect cardinality before removing any join.")
    if tree.find(exp.Subquery):
        advice.append("Check the plan for repeated subquery work. Compare an equivalent join or CTE when appropriate.")
    if tree.find(exp.Group):
        advice.append("Check grouping cardinality and reduce the input before aggregating where semantics allow.")
    where = tree.args.get("where")
    if where and any(node.find(exp.Column) for node in where.find_all(exp.Func)):
        advice.append("A function wraps a filter column. Consider a range predicate or an expression index when equivalent.")

    sources = list(tree.find_all(exp.Table))
    tables: dict[str, Table] = {}
    for source in sources:
        if source.db:
            tables[source.alias_or_name] = find_table(source, catalog, adapter.dialect)
    for column in filter_columns(where):
        table = tables.get(column.table) if column.table else next(iter(tables.values())) if len(tables) == 1 else None
        if table and table.kind == "table" and column.name in {item.name for item in table.columns}:
            leading = {item.columns[0] for item in table.indexes if item.columns} | set(table.primary_keys[:1])
            if column.name not in leading:
                indexes.append(f"Evaluate an index beginning with {table.key}.{column.name} if this predicate is selective.")

    distinct = tree.args.get("distinct")
    if isinstance(tree, exp.Select) and distinct and not distinct.args.get("on"):
        if len(sources) == 1 and len(tables) == 1 and not tree.args.get("joins") and not tree.args.get("group") and not tree.find(exp.AggFunc):
            table = next(iter(tables.values()))
            selected = {column.name for expression in tree.expressions
                        if isinstance((column := expression.unalias()), exp.Column)}
            nonnullable = {column.name for column in table.columns if not column.nullable}
            required = set(table.primary_keys)
            if table.kind == "table" and required and required <= selected and required <= nonnullable:
                tree.set("distinct", None)
                checked_candidate = validate_sql(canonicalize(tree, adapter.dialect), request.parameters, catalog,
                                                 adapter.dialect, adapter.spec.masked_columns)
                if checked_candidate.valid:
                    candidate = checked_candidate.sql
                    advice.append("The projection includes the table's complete primary key, so DISTINCT is redundant.")
        if not candidate:
            advice.append("Confirm DISTINCT is needed. It may add sorting or hashing.")
    executor.audit(owner, request.connection_id, "optimize", "success", checked.sql)
    return Optimization(
        original_query=request.sql, optimized_query=candidate,
        explanation=advice or ["No straightforward rewrite was found for this statement."],
        index_recommendations=list(dict.fromkeys(indexes)),
        trade_offs=["Recommendations are unmeasured. Compare plans and benchmark with representative data.",
                    "Additional indexes use storage and can increase write cost."] if indexes else
                   ["Compare plans and benchmark before adopting changes."],
    )
