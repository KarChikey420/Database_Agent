import ssl

from pymysql.connections import Connection as MySQLConnection
from pymysql.constants import CLIENT
from pymysql.err import OperationalError
from sqlalchemy import event
from sqlalchemy.engine import Engine, URL

from app.adapters.base import SQLAdapter


class TLSCheckingConnection(MySQLConnection):
    def _request_authentication(self) -> None:
        if self.ssl and not self.server_capabilities & CLIENT.SSL:
            raise OperationalError(2026, "The database server did not offer TLS.")
        super()._request_authentication()


class MySQLAdapter(SQLAdapter):
    driver = "mysql+pymysql"
    dialect = "mysql"
    databases_sql = "SHOW DATABASES"
    procedures_sql = ("SELECT ROUTINE_SCHEMA, ROUTINE_NAME, ROUTINE_TYPE "
                      "FROM information_schema.ROUTINES ORDER BY 1, 2")
    system_schemas = frozenset({"information_schema", "performance_schema", "mysql", "sys"})

    def connect_options(self) -> dict:
        options = {"connect_timeout": self.timeout, "read_timeout": self.timeout + 2,
                   "write_timeout": self.timeout, "init_command": "SET SESSION TRANSACTION READ ONLY"}
        if self.spec.ssl_mode == "disable":
            options["ssl_disabled"] = True
        else:
            context = ssl.create_default_context()
            if self.spec.ssl_mode == "require":
                context.check_hostname = False
                context.verify_mode = ssl.CERT_NONE
            options["ssl"] = context
        return options

    def connect(self, url: URL) -> Engine:
        engine = super().connect(url)


        @event.listens_for(engine, "do_connect")
        def enforce_tls(_dialect, _record, args, options):
            return TLSCheckingConnection(*args, **options)

        @event.listens_for(engine, "connect")
        def set_session(connection, _):
            with connection.cursor() as cursor:
                cursor.execute("SET SESSION MAX_EXECUTION_TIME = %s", (self.timeout * 1000,))

        return engine
