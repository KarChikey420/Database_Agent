import sqlite3
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.engine import Connection, Engine, URL
from sqlalchemy.pool import QueuePool

from app.adapters.base import SQLAdapter


class SQLiteAdapter(SQLAdapter):
    driver = "sqlite"
    dialect = "sqlite"
    validation_sql = "SELECT name FROM sqlite_master LIMIT 1"
    system_schemas = frozenset({"temp"})

    def connect(self, url: URL) -> Engine:
        uri = Path(url.database or "").as_uri() + "?mode=ro"

        def open_read_only() -> sqlite3.Connection:
            connection = sqlite3.connect(uri, uri=True, timeout=self.timeout, check_same_thread=False)
            connection.execute("PRAGMA query_only = ON")
            return connection

        return create_engine(url, creator=open_read_only, poolclass=QueuePool, pool_size=3, max_overflow=2,
                             pool_timeout=self.timeout, pool_pre_ping=True, hide_parameters=True)

    def list_databases(self, connection: Connection) -> list[str]:
        return ["main"]
