from typing import Literal, TypeAlias

from pydantic import BaseModel, Field

Scalar: TypeAlias = str | int | float | bool | None
Mode = Literal["generate", "read", "explorer", "developer"]


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=6000)
    connection_id: str | None = Field(None, max_length=64)
    conversation_id: str | None = Field(None, max_length=64)
    mode: Mode = "read"


class QueryRequest(BaseModel):
    connection_id: str = Field(min_length=1, max_length=64)
    sql: str = Field(min_length=1, max_length=20000)
    parameters: dict[str, Scalar] = Field(default_factory=dict, max_length=100)


class QueryPlan(BaseModel):
    purpose: str = ""
    steps: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    clarification: str = ""


class SQLDraft(BaseModel):
    sql: str = Field(max_length=20000)
    parameters: dict[str, Scalar] = Field(default_factory=dict, max_length=100)
    explanation: str = ""


class Validation(BaseModel):
    valid: bool
    kind: Literal["read", "script", "invalid"] = "invalid"
    sql: str = ""
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    sensitive: bool = False


class QueryResult(BaseModel):
    columns: list[str]
    rows: list[list[Scalar]]
    row_count: int
    elapsed_ms: int
    truncated: bool
    masked: bool


class AgentResponse(BaseModel):
    message: str
    sql: str = ""
    parameters: dict[str, Scalar] = Field(default_factory=dict)
    dialect: str
    mode: Mode
    assumptions: list[str] = Field(default_factory=list)
    validation: Validation | None = None
    result: QueryResult | None = None
    tables: list[str] = Field(default_factory=list)
    retries: int = 0
    connection_id: str | None = None
    conversation_id: str | None = None
