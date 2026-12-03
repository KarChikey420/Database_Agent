from typing import TypedDict

from app.adapters.base import SQLAdapter
from app.models.agent import AgentResponse, ChatRequest, Mode, QueryPlan, QueryResult, SQLDraft, Validation
from app.models.catalog import Catalog, SchemaMatches


class AgentState(TypedDict, total=False):
    owner: str
    request: ChatRequest
    mode: Mode
    connection_id: str
    adapter: SQLAdapter
    dialect: str
    history: list[dict[str, str]]
    intent: str
    catalog: Catalog
    retrieved: SchemaMatches
    relationships: list[dict]
    plan: QueryPlan
    draft: SQLDraft
    validation: Validation
    approval: str
    result: QueryResult
    error: str
    retryable: bool
    retries: int
    summary: str
    response: AgentResponse
