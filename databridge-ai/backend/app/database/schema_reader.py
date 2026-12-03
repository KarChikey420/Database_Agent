from collections.abc import Callable
from hashlib import sha256
from typing import TypeVar

from sqlalchemy import inspect
from sqlalchemy.engine import Connection
from sqlalchemy.exc import SQLAlchemyError

from app.adapters.base import SQLAdapter
from app.database.connection_manager import ConnectionManager
from app.database.metadata import Metadata
from app.models.catalog import Catalog, Column, ForeignKey, Index, Table
from app.services.cache import Cache
from app.services.relationships import discover_relationships
from app.utils.errors import AppError

T = TypeVar("T")


def optional(call: Callable[[], T], fallback: T) -> T:
    try:
        return call()
    except (NotImplementedError, SQLAlchemyError):
        return fallback


def inspect_catalog(adapter: SQLAdapter, connection: Connection) -> Catalog:
    inspector = inspect(connection)
    schemas = adapter.list_schemas(connection)
    tables = []
    allowed_tables = set(adapter.spec.allowed_tables)
    for schema in schemas:
        objects = [(name, "table") for name in inspector.get_table_names(schema)]
        objects.extend((name, "view") for name in optional(lambda: inspector.get_view_names(schema), []))
        for name, kind in sorted(objects):
            if allowed_tables and f"{schema}.{name}" not in allowed_tables:
                continue
            fields = inspector.get_columns(name, schema)
            primary_keys = []
            foreign_keys = []
            indexes = []
            definition = None
            if kind == "table":
                primary_keys = inspector.get_pk_constraint(name, schema).get("constrained_columns") or []
                foreign_keys = [
                    ForeignKey(columns=item["constrained_columns"], target_schema=item["referred_schema"] or schema,
                               target_table=item["referred_table"], target_columns=item["referred_columns"])
                    for item in inspector.get_foreign_keys(name, schema)
                ]
                unique = optional(lambda: inspector.get_unique_constraints(name, schema), [])
                indices = optional(lambda: inspector.get_indexes(name, schema), [])
                indexes = [
                    Index(name=item["name"], columns=[value for value in item.get("column_names", []) if value],
                          unique=bool(item.get("unique", default)))
                    for group, default in ((indices, False), (unique, True)) for item in group
                ]
            else:
                definition = optional(lambda: inspector.get_view_definition(name, schema), None)
            comment = optional(lambda: inspector.get_table_comment(name, schema).get("text"), None)
            tables.append(Table(
                schema_name=schema, name=name, kind=kind, description=comment, definition=definition,
                columns=[Column(name=col["name"], type=str(col["type"]), nullable=bool(col["nullable"]),
                                description=col.get("comment")) for col in fields],
                primary_keys=primary_keys, foreign_keys=foreign_keys, indexes=indexes,
            ))
    available = {(table.schema_name, table.name) for table in tables}
    for table in tables:
        table.foreign_keys = [fk for fk in table.foreign_keys if (fk.target_schema, fk.target_table) in available]
    return Catalog(databases=optional(lambda: adapter.list_databases(connection), []), schemas=schemas,
                   tables=tables, relationships=discover_relationships(tables),
                   procedures=optional(lambda: adapter.list_procedures(connection, schemas), []) if not allowed_tables else [])


class SchemaReader:
    def __init__(self, metadata: Metadata, connections: ConnectionManager, cache: Cache):
        self.metadata = metadata
        self.connections = connections
        self.cache = cache

    @staticmethod
    def key(owner: str, connection_id: str) -> str:
        return f"databridge:catalog:{owner}:{connection_id}"

    def forget(self, owner: str, connection_id: str) -> None:
        self.cache.delete(self.key(owner, connection_id))

    def get(self, owner: str, connection_id: str) -> Catalog:
        self.connections.get(owner, connection_id)
        key = self.key(owner, connection_id)
        cached = self.cache.get(key)
        if cached:
            return Catalog.model_validate_json(cached)
        with self.metadata.transaction() as db:
            saved = db.execute("SELECT payload FROM catalogs WHERE connection_id = ?", (connection_id,)).fetchone()
        if saved:
            self.cache.set(key, saved["payload"], 300)
            return Catalog.model_validate_json(saved["payload"])
        return self.refresh(owner, connection_id)

    def refresh(self, owner: str, connection_id: str) -> Catalog:
        adapter = self.connections.adapter(owner, connection_id)
        try:
            with adapter.metadata_connection() as connection:
                catalog = inspect_catalog(adapter, connection)
        except SQLAlchemyError:
            raise AppError(502, "schema_unavailable", "Schema discovery failed. Check database permissions and availability.") from None
        catalog.fingerprint = sha256(catalog.model_dump_json().encode()).hexdigest()
        with self.metadata.transaction() as db:
            db.execute("BEGIN IMMEDIATE")
            exists = db.execute("SELECT id FROM connections WHERE owner = ? AND id = ?", (owner, connection_id)).fetchone()
            if not exists:
                raise AppError(404, "connection_not_found", "Connection not found.")
            previous = db.execute("SELECT version, fingerprint FROM catalogs WHERE connection_id = ?", (connection_id,)).fetchone()
            if previous:
                catalog.version = previous["version"] + (previous["fingerprint"] != catalog.fingerprint)
            db.execute(
                "INSERT INTO catalogs VALUES (?, ?, ?, ?) ON CONFLICT(connection_id) DO UPDATE "
                "SET version=excluded.version, fingerprint=excluded.fingerprint, payload=excluded.payload",
                (connection_id, catalog.version, catalog.fingerprint, catalog.model_dump_json()),
            )
        self.cache.set(self.key(owner, connection_id), catalog.model_dump_json(), 300)
        return catalog
