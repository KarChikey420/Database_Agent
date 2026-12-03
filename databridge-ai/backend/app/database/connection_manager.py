import json
import sqlite3
from threading import RLock
from uuid import uuid4

from cryptography.fernet import Fernet, InvalidToken

from app.adapters.base import SQLAdapter
from app.adapters.factory import AdapterFactory
from app.config import Settings
from app.database.metadata import Metadata
from app.models.connections import ConnectionInfo, ConnectionSpec
from app.utils.errors import AppError


class ConnectionManager:
    def __init__(self, metadata: Metadata, settings: Settings):
        self.metadata = metadata
        self.cipher = Fernet(settings.encryption_key.get_secret_value().encode())
        self.factory = AdapterFactory(settings)
        self.adapters: dict[str, SQLAdapter] = {}
        self.lock = RLock()

    def _row(self, owner: str, connection_id: str) -> sqlite3.Row:
        with self.metadata.transaction() as db:
            row = db.execute("SELECT * FROM connections WHERE owner = ? AND id = ?", (owner, connection_id)).fetchone()
        if row is None:
            raise AppError(404, "connection_not_found", "Connection not found.")
        return row

    def _decode(self, row: sqlite3.Row) -> ConnectionSpec:
        try:
            return ConnectionSpec.model_validate_json(self.cipher.decrypt(row["encrypted"]))
        except InvalidToken:
            raise AppError(503, "credential_key_invalid", "Saved credentials cannot be decrypted.") from None

    def _info(self, connection_id: str, spec: ConnectionSpec) -> ConnectionInfo:
        url = self.factory.credentials(spec)
        return ConnectionInfo(
            id=connection_id, name=spec.name, db_type=spec.db_type, host=url.host or "",
            port=url.port, database=url.database or "", ssl_mode=spec.ssl_mode,
            allowed_schemas=spec.allowed_schemas, allowed_tables=spec.allowed_tables, masked_columns=spec.masked_columns,
            sap_business_one=spec.sap_business_one,
        )

    def test(self, spec: ConnectionSpec) -> str:
        adapter = self.factory.create(spec)
        try:
            adapter.test()
            return adapter.dialect
        finally:
            adapter.disconnect()

    def create(self, owner: str, spec: ConnectionSpec) -> ConnectionInfo:
        self.test(spec)
        data = spec.model_dump(mode="json")
        data["password"] = spec.password.get_secret_value()
        data["connection_string"] = spec.connection_string.get_secret_value()
        encrypted = self.cipher.encrypt(json.dumps(data).encode())
        connection_id = str(uuid4())
        try:
            with self.metadata.transaction() as db:
                db.execute("INSERT INTO connections VALUES (?, ?, ?, ?, ?)",
                           (connection_id, owner, spec.name, spec.db_type, encrypted))
        except sqlite3.IntegrityError:
            raise AppError(409, "connection_exists", "A connection already uses this name.") from None
        return self._info(connection_id, spec)

    def list(self, owner: str) -> list[ConnectionInfo]:
        with self.metadata.transaction() as db:
            rows = db.execute("SELECT * FROM connections WHERE owner = ? ORDER BY name", (owner,)).fetchall()
        return [self._info(row["id"], self._decode(row)) for row in rows]

    def get(self, owner: str, connection_id: str) -> ConnectionInfo:
        return self._info(connection_id, self._decode(self._row(owner, connection_id)))

    def adapter(self, owner: str, connection_id: str) -> SQLAdapter:
        with self.lock:
            row = self._row(owner, connection_id)
            if connection_id not in self.adapters:
                if len(self.adapters) >= 32:
                    self.adapters.pop(next(iter(self.adapters))).disconnect()
                self.adapters[connection_id] = self.factory.create(self._decode(row))
            return self.adapters[connection_id]

    def delete(self, owner: str, connection_id: str) -> None:
        with self.lock:
            self._row(owner, connection_id)
            with self.metadata.transaction() as db:
                db.execute("DELETE FROM connections WHERE owner = ? AND id = ?", (owner, connection_id))
            adapter = self.adapters.pop(connection_id, None)
            if adapter:
                adapter.disconnect()

    def close(self) -> None:
        for adapter in self.adapters.values():
            adapter.disconnect()
        self.adapters.clear()
