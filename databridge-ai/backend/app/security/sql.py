import re
from collections.abc import Iterable

import sqlglot
from sqlglot import exp
from sqlglot.dialects.sqlite import SQLite
from sqlglot.errors import SqlglotError
from sqlglot.optimizer.qualify import qualify
from sqlglot.optimizer.scope import traverse_scope

from app.models.agent import Scalar, Validation
from app.models.catalog import Catalog, Table

BLOCKED_NODES = frozenset({
    "Alter", "Call", "Command", "Copy", "Create", "Delete", "Drop", "Execute", "Grant", "Hint",
    "Insert", "Into", "LoadData", "Lock", "Merge", "NextValueFor", "OpenJSON", "Parameter",
    "Pragma", "PropertyEQ", "Revoke", "SessionParameter", "Set", "Transaction", "TruncateTable",
    "Use", "UserDefinedFunction",
})
SAFE_ANONYMOUS = frozenset({
    "ABS", "AGE", "ARRAY_AGG", "CEILING", "CHAR_LENGTH", "CONCAT", "CONCAT_WS", "CONVERT",
    "COUNT_BIG", "DATE", "DATEDIFF", "DATE_FORMAT", "DATEADD", "DATEDIFF_BIG", "DATEFROMPARTS",
    "DATENAME", "DATEPART", "DAY", "EOMONTH", "FORMAT", "GETDATE", "GETUTCDATE", "GREATEST",
    "IIF", "ISNULL", "JSON_EXTRACT", "JSON_VALUE", "JULIANDAY", "LAST_DAY", "LEAST", "LEN",
    "LOWER", "LTRIM", "MONTH", "NULLIF", "NVL", "REPLACE", "ROUND", "RTRIM", "SIGN",
    "SOUNDEX", "STRFTIME", "STRING_AGG", "SUBSTR", "TIME", "TO_CHAR", "TO_DATE", "TRIM",
    "TRY_CONVERT", "TYPEOF", "UNIXEPOCH", "UPPER", "YEAR",
})
FORBIDDEN_FUNCTIONS = frozenset({
    "BENCHMARK", "DBLINK", "INTO", "LOAD_EXTENSION", "LOAD_FILE", "NEXTVAL", "OPENROWSET",
    "PG_ADVISORY_LOCK", "PG_SLEEP", "PG_TERMINATE_BACKEND", "READFILE", "SET_CONFIG",
    "SETVAL", "SLEEP", "WRITEFILE", "XP_CMDSHELL",
})
SENSITIVE = re.compile(
    r"password|passwd|secret|token|credential|(^|_)(email|ssn|phone|salary|mobile|iban|pan|aadhaar|dob)($|_)"
    r"|social.?security|credit.?card|api.?key|date.?of.?birth",
    re.I,
)
BIND = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]{0,63}$")


class InvalidSQL(Exception):
    pass


class SQLiteReadGenerator(SQLite.Generator):
    def tablealias_sql(self, expression: exp.TableAlias) -> str:
        if isinstance(expression.parent, exp.CTE) and expression.args.get("columns"):
            columns = self.expressions(expression, key="columns", flat=True)
            return f"{self.sql(expression, 'this')}({columns})"
        return super().tablealias_sql(expression)


def canonicalize(tree: exp.Expression, dialect: str) -> str:
    options = {"comments": False, "unsupported_level": sqlglot.ErrorLevel.RAISE}
    if dialect == "sqlite":
        return SQLiteReadGenerator(dialect=SQLite(), **options).generate(tree)
    return tree.sql(dialect=dialect, **options)


def sensitive_name(name: str, configured: Iterable[str]) -> bool:
    return bool(SENSITIVE.search(name)) or name.casefold() in configured


def match_identifier(node: exp.Expression | None, actual: str, dialect: str) -> bool:
    if not isinstance(node, exp.Identifier):
        return False
    if dialect == "postgres":
        return (node.name if node.quoted else node.name.lower()) == actual
    if dialect == "mysql":
        return node.name == actual
    return node.name.casefold() == actual.casefold()


def find_table(source: exp.Table, catalog: Catalog, dialect: str) -> Table:
    if source.args.get("catalog") or not isinstance(source.this, exp.Identifier):
        raise InvalidSQL("Use ordinary tables or views in the selected database.")
    namespace = source.args.get("db")
    candidates = [
        table for table in catalog.tables if match_identifier(source.this, table.name, dialect)
        and (namespace is None or match_identifier(namespace, table.schema_name, dialect))
    ]
    if len(candidates) != 1:
        raise InvalidSQL("A referenced object is unavailable or ambiguous. Use an authorized schema-qualified name.")
    return candidates[0]


def check_read_safety(tree: exp.Expression) -> None:
    for node in tree.walk():
        if type(node).__name__ in BLOCKED_NODES or isinstance(node, exp.DML):
            raise InvalidSQL("This statement uses a construct blocked by the read-only policy.")
        if isinstance(node, exp.Table) and (
            not isinstance(node.this, exp.Identifier) or node.args.get("hints") or node.args.get("version")
        ):
            raise InvalidSQL("Table functions, table hints and versioned reads are blocked.")
        if isinstance(node, exp.Dot) and isinstance(node.expression, exp.Func):
            raise InvalidSQL("Schema-qualified functions are blocked.")
        if isinstance(node, exp.Anonymous) and node.name.upper() not in SAFE_ANONYMOUS:
            raise InvalidSQL("The query calls a function outside the permitted built-in set.")
        if isinstance(node, exp.Func) and node.sql_name().upper() in FORBIDDEN_FUNCTIONS:
            raise InvalidSQL("The query calls a function blocked by the read-only policy.")


def relationship_warnings(tree: exp.Expression, catalog: Catalog) -> list[str]:
    def edge(source: str, column: str, target: str, target_column: str) -> frozenset:
        return frozenset(((source.casefold(), column.casefold()), (target.casefold(), target_column.casefold())))

    known = [
        {edge(item.source, left, item.target, right) for left, right in zip(item.source_columns, item.target_columns)}
        for item in catalog.relationships
    ]
    warnings = set()
    for scope in traverse_scope(tree):
        aliases = {alias: f"{source.db}.{source.name}" for alias, (_, source) in scope.selected_sources.items()
                   if isinstance(source, exp.Table) and source.db}
        for join in scope.expression.args.get("joins", []):
            condition = join.args.get("on")
            if condition is None:
                if not join.args.get("using") and join.kind != "CROSS":
                    warnings.add("Check the join condition against declared or inferred relationships.")
                continue
            pairs = set()
            for equality in condition.find_all(exp.EQ):
                left, right = equality.this, equality.expression
                if isinstance(left, exp.Column) and isinstance(right, exp.Column):
                    source, target = aliases.get(left.table), aliases.get(right.table)
                    if source and target and left.table != right.table:
                        pairs.add(edge(source, left.name, target, right.name))
            if pairs and not any(columns and columns <= pairs for columns in known):
                warnings.add("The join uses columns without a matching catalog relationship. Verify these keys.")
    return sorted(warnings)


def validate_sql(
    sql: str, parameters: dict[str, Scalar], catalog: Catalog, dialect: str,
    masked_columns: Iterable[str] = (), allow_script: bool = False,
) -> Validation:
    try:
        statements = [item for item in sqlglot.parse(sql, read=dialect) if item is not None]
        if not statements:
            raise InvalidSQL("Enter a SQL statement.")
        if len(statements) != 1 or not isinstance(statements[0], (exp.Select, exp.SetOperation)):
            if allow_script:
                return Validation(valid=True, kind="script", sql=sql, warnings=[
                    "Script generation only. Review object names, privileges and dialect syntax before using this script.",
                ])
            raise InvalidSQL("Execution requires one read-only SELECT statement.")
        tree = statements[0]
        check_read_safety(tree)
        schema: dict[str, dict[str, dict[str, str]]] = {}
        working = tree.copy()
        checked = set()
        for scope in traverse_scope(working):
            for _, source in scope.selected_sources.values():
                if not isinstance(source, exp.Table):
                    continue
                table = find_table(source, catalog, dialect)
                source.set("db", exp.to_identifier(table.schema_name, quoted=True))
                source.set("this", exp.to_identifier(table.name, quoted=True))
                schema.setdefault(table.schema_name, {})[table.name] = {column.name: "UNKNOWN" for column in table.columns}
                checked.add((table.schema_name, table.name))
        if tree.find(exp.Into):
            raise InvalidSQL("SELECT INTO is blocked.")
        qualified = qualify(working.copy(), dialect=dialect, schema=schema, infer_schema=False)
        names = {placeholder.name for placeholder in tree.find_all(exp.Placeholder)}
        if any(not BIND.fullmatch(name) for name in names) or names != set(parameters):
            raise InvalidSQL("Use named parameters and supply exactly one value for each name.")
        for placeholder in working.find_all(exp.Placeholder):
            placeholder.replace(exp.Var(this=f":{placeholder.name}"))
        canonical = canonicalize(working, dialect)
        columns = {column.name.casefold() for column in qualified.find_all(exp.Column)}
        masks = {name.casefold() for name in masked_columns}
        sensitive = any(
            sensitive_name(col.name, masks) or f"{table.key}.{col.name}".casefold() in masks
            for table in catalog.tables if (table.schema_name, table.name) in checked
            for col in table.columns if col.name.casefold() in columns
        )
        if dialect != "sqlite":
            sensitive = sensitive or any(table.kind == "view" and (table.schema_name, table.name) in checked
                                         for table in catalog.tables)
        warnings = relationship_warnings(qualified, catalog)
        return Validation(valid=True, kind="read", sql=canonical, warnings=warnings, sensitive=sensitive)
    except InvalidSQL as error:
        return Validation(valid=False, errors=[str(error)])
    except SqlglotError:
        return Validation(valid=False, errors=["SQL syntax, aliases or column references could not be validated for this dialect."])
