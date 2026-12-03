from sqlalchemy import event
from sqlalchemy.engine import Engine, URL

from app.adapters.base import SQLAdapter


class SQLServerAdapter(SQLAdapter):
    driver = "mssql+pyodbc"
    dialect = "tsql"
    databases_sql = ("SELECT name FROM sys.databases WHERE HAS_DBACCESS(name) = 1 "
                     "AND state = 0 ORDER BY name")
    procedures_sql = ("SELECT SCHEMA_NAME(schema_id), name, type_desc FROM sys.procedures ORDER BY 1, 2")
    system_schemas = frozenset({"sys", "information_schema", "guest"})

    def connect(self, url: URL) -> Engine:
        engine = super().connect(url)

        @event.listens_for(engine, "connect")
        def set_timeout(connection, _):
            connection.timeout = self.timeout

        return engine

    def connect_options(self) -> dict:
        return {"timeout": self.timeout}
