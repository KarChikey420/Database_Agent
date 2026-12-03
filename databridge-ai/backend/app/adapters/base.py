from abc import ABC
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from sqlalchemy import create_engine, inspect
from sqlalchemy.engine import Connection, Engine, URL
from sqlalchemy.exc import SQLAlchemyError

from app.models.connections import ConnectionSpec
from app.utils.errors import AppError


class SQLAdapter(ABC):
    driver: str
    dialect: str
    validation_sql = "SELECT 1"
    databases_sql: str = ""
    procedures_sql: str = ""
    system_schemas: frozenset[str] = frozenset()

    def __init__(self, url: URL, spec: ConnectionSpec, timeout: int):
        self.spec = spec
        self.timeout = timeout
        self.engine = self.connect(url)

    def connect(self, url: URL) -> Engine:
        return create_engine(
            url, connect_args=self.connect_options(), pool_pre_ping=True, pool_size=3,
            max_overflow=2, pool_timeout=self.timeout, pool_recycle=900, hide_parameters=True,
        )

    def connect_options(self) -> dict[str, Any]:
        return {}

    @contextmanager
    def metadata_connection(self) -> Iterator[Connection]:
        with self.engine.connect() as connection:
            yield connection

    def test(self) -> None:
        try:
            with self.metadata_connection() as connection:
                connection.exec_driver_sql(self.validation_sql)
        except (SQLAlchemyError, OSError, ValueError):
            raise AppError(400, "database_connection_failed",
                           "Connection failed. Check the address, credentials, driver and TLS settings.") from None

    def disconnect(self) -> None:
        self.engine.dispose()

    def list_databases(self, connection: Connection) -> list[str]:
        if not self.databases_sql:
            return [self.engine.url.database or "main"]
        return list(connection.exec_driver_sql(self.databases_sql).scalars())

    def list_schemas(self, connection: Connection) -> list[str]:
        names = inspect(connection).get_schema_names()
        return sorted(name for name in names if name.casefold() not in self.system_schemas
                      and not name.casefold().startswith("pg_temp_")
                      and (not self.spec.allowed_schemas or name in self.spec.allowed_schemas))

    def list_procedures(self, connection: Connection, schemas: list[str]) -> list[dict[str, str]]:
        if not self.procedures_sql or not schemas:
            return []
        return [{"schema": schema, "name": name, "type": kind} for schema, name, kind in
                connection.exec_driver_sql(self.procedures_sql) if schema in schemas]

    def quote(self, identifier: str) -> str:
        return self.engine.dialect.identifier_preparer.quote_identifier(identifier)
