from app.adapters.base import SQLAdapter


class PostgreSQLAdapter(SQLAdapter):
    driver = "postgresql+psycopg"
    dialect = "postgres"
    databases_sql = ("SELECT datname FROM pg_catalog.pg_database WHERE datallowconn "
                     "AND NOT datistemplate AND has_database_privilege(datname, 'CONNECT') ORDER BY datname")
    procedures_sql = ("SELECT routine_schema, routine_name, routine_type "
                      "FROM information_schema.routines ORDER BY 1, 2")
    system_schemas = frozenset({"pg_catalog", "information_schema", "pg_toast"})

    def connect_options(self) -> dict:
        return {
            "connect_timeout": self.timeout, "sslmode": self.spec.ssl_mode,
            "options": f"-c statement_timeout={self.timeout * 1000} -c default_transaction_read_only=on -c search_path=pg_catalog",
        }
