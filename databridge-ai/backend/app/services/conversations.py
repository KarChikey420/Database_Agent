from __future__ import annotations

from uuid import uuid4

from app.database.metadata import Metadata
from app.models.agent import AgentResponse
from app.models.conversations import AuditEntry, Conversation, ConversationDetail, Turn
from app.utils.errors import AppError


class Conversations:
    def __init__(self, metadata: Metadata):
        self.metadata = metadata

    def list(self, owner: str) -> list[Conversation]:
        with self.metadata.transaction() as db:
            rows = db.execute("SELECT * FROM conversations WHERE owner = ? ORDER BY created DESC, rowid DESC LIMIT 200",
                              (owner,)).fetchall()
        return [Conversation.model_validate(dict(row)) for row in rows]

    @staticmethod
    def _record(db, owner: str, conversation_id: str):
        row = db.execute("SELECT * FROM conversations WHERE id = ? AND owner = ?", (conversation_id, owner)).fetchone()
        if row is None:
            raise AppError(404, "conversation_not_found", "Conversation not found.")
        return row

    def connection_context(self, owner: str, conversation_id: str) -> tuple[str, list[dict[str, str]]]:
        with self.metadata.transaction() as db:
            record = self._record(db, owner, conversation_id)
            history = db.execute("SELECT question, response FROM turns WHERE conversation_id = ? ORDER BY id DESC LIMIT 6",
                                 (conversation_id,)).fetchall()
        context = []
        for row in reversed(history):
            answer = AgentResponse.model_validate_json(row["response"])
            context.append({"question": row["question"], "message": answer.message[:1200], "sql": answer.sql[:4000]})
        return record["connection_id"], context

    def get(self, owner: str, conversation_id: str) -> ConversationDetail:
        with self.metadata.transaction() as db:
            record = self._record(db, owner, conversation_id)
            rows = db.execute("SELECT * FROM turns WHERE conversation_id = ? ORDER BY id DESC LIMIT 200",
                              (conversation_id,)).fetchall()
        return ConversationDetail(**dict(record), turns=[
            Turn(question=row["question"], response=AgentResponse.model_validate_json(row["response"]),
                 created=row["created"]) for row in reversed(rows)
        ])

    def append(self, owner: str, connection_id: str, conversation_id: str | None,
               question: str, response: AgentResponse) -> AgentResponse:
        with self.metadata.transaction() as db:
            db.execute("BEGIN IMMEDIATE")
            if conversation_id:
                record = self._record(db, owner, conversation_id)
                if record["connection_id"] != connection_id:
                    raise AppError(409, "conversation_connection_mismatch", "Use this conversation's connection.")
            else:
                owned = db.execute("SELECT 1 FROM connections WHERE id = ? AND owner = ?", (connection_id, owner)).fetchone()
                if not owned:
                    raise AppError(404, "connection_not_found", "Connection not found.")
                conversation_id = str(uuid4())
                title = " ".join(question.split())[:100] or "Conversation"
                db.execute("INSERT INTO conversations (id, owner, connection_id, title) VALUES (?, ?, ?, ?)",
                           (conversation_id, owner, connection_id, title))
            response = response.model_copy(update={"conversation_id": conversation_id})
            payload = response.model_dump_json(exclude={"result", "parameters"})
            db.execute("INSERT INTO turns (conversation_id, question, response) VALUES (?, ?, ?)",
                       (conversation_id, question, payload))
        return response

    def delete(self, owner: str, conversation_id: str) -> None:
        with self.metadata.transaction() as db:
            cursor = db.execute("DELETE FROM conversations WHERE id = ? AND owner = ?", (conversation_id, owner))
            if cursor.rowcount != 1:
                raise AppError(404, "conversation_not_found", "Conversation not found.")

    def activity(self, owner: str) -> list[AuditEntry]:
        with self.metadata.transaction() as db:
            rows = db.execute(
                "SELECT id, connection_id, operation, outcome, elapsed_ms, row_count, created FROM audit "
                "WHERE owner = ? AND outcome != 'started' ORDER BY id DESC LIMIT 200", (owner,),
            ).fetchall()
        return [AuditEntry.model_validate(dict(row)) for row in rows]
