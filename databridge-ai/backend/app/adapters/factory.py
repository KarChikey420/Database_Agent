from pathlib import Path

from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError

from app.adapters.base import SQLAdapter
from app.adapters.mssql import SQLServerAdapter
from app.adapters.mysql import MySQLAdapter
from app.adapters.postgres import PostgreSQLAdapter
from app.adapters.sqlite import SQLiteAdapter
from app.config import PROJECT_ROOT, Settings
from app.models.connections import ConnectionSpec
from app.utils.errors import AppError

ADAPTERS: dict[str, type[SQLAdapter]] = {
    "sqlite": SQLiteAdapter, "postgresql": PostgreSQLAdapter, "mysql": MySQLAdapter, "mssql": SQLServerAdapter,
}
PORTS = {"postgresql": 5432, "mysql": 3306, "mssql": 1433}
ODBC_DRIVER = "ODBC Driver 18 for SQL Server"


class AdapterFactory:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.allowed_hosts = {host.strip().casefold() for host in settings.allowed_database_hosts.split(",")
                              if host.strip()}
        self.sqlite_root = (PROJECT_ROOT / settings.sqlite_root).resolve()

    def credentials(self, spec: ConnectionSpec) -> URL:
        raw = spec.connection_string.get_secret_value()
        if not raw:
            return URL.create(spec.db_type, username=spec.username or None,
                              password=spec.password.get_secret_value() or None,
                              host=spec.host or None, port=spec.port, database=spec.database or None)
        try:
            url = make_url(raw)
            if url.drivername not in {spec.db_type, ADAPTERS[spec.db_type].driver} or url.query:
                raise ValueError
            if url.port is not None and not 1 <= url.port <= 65535:
                raise ValueError
            return url
        except (ArgumentError, TypeError, ValueError):
            raise AppError(422, "connection_url_invalid",
                           "Use a connection URL for the selected database type without URL options.") from None

    def url(self, spec: ConnectionSpec) -> URL:
        url = self.credentials(spec)
        if spec.db_type == "sqlite":
            if url.host or url.username or url.port or not url.database:
                raise AppError(422, "sqlite_path_invalid", "Specify a SQLite file inside the configured data directory.")
            try:
                path = (self.sqlite_root / Path(url.database)).resolve(strict=True)
            except (OSError, RuntimeError, ValueError):
                raise AppError(422, "sqlite_path_invalid", "Specify an existing SQLite database file.") from None
            if not path.is_relative_to(self.sqlite_root) or not path.is_file() or path == self.settings.metadata_path.resolve():
                raise AppError(403, "sqlite_path_forbidden", "That SQLite file is outside the permitted data scope.")
            return URL.create("sqlite", database=path.as_posix())
        host = (url.host or "").casefold()
        if not host or host not in self.allowed_hosts or any(char in host for char in "/\\;,{}\x00 \r\n"):
            raise AppError(403, "host_forbidden", "The database host is outside the configured allowlist.")
        if not url.database or not url.username:
            raise AppError(422, "connection_fields_required", "Database and username are required.")
        if self.settings.app_env == "production" and spec.ssl_mode != "verify-full":
            raise AppError(422, "tls_required", "Production database connections require certificate verification.")
        query = {}
        if spec.db_type == "mssql":
            query = {"driver": ODBC_DRIVER, "Encrypt": "no" if spec.ssl_mode == "disable" else "yes",
                     "TrustServerCertificate": "no" if spec.ssl_mode == "verify-full" else "yes",
                     "ApplicationIntent": "ReadOnly"}
        return URL.create(ADAPTERS[spec.db_type].driver, username=url.username, password=url.password,
                          host=host, port=url.port or PORTS[spec.db_type], database=url.database, query=query)

    def create(self, spec: ConnectionSpec) -> SQLAdapter:
        url = self.url(spec)
        try:
            return ADAPTERS[spec.db_type](url, spec, self.settings.query_timeout_seconds)
        except (ImportError, OSError):
            raise AppError(503, "database_driver_missing", "The database driver is unavailable.") from None
