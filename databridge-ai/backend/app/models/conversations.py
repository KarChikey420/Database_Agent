from pydantic import BaseModel

from app.models.agent import AgentResponse


class Conversation(BaseModel):
    id: str
    connection_id: str
    title: str
    created: str


class Turn(BaseModel):
    question: str
    response: AgentResponse
    created: str


class ConversationDetail(Conversation):
    turns: list[Turn]


class AuditEntry(BaseModel):
    id: int
    connection_id: str
    operation: str
    outcome: str
    elapsed_ms: int | None
    row_count: int | None
    created: str
