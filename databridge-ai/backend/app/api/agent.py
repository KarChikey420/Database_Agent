from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.api.deps import AppServices, Owner
from app.models.agent import AgentResponse, ChatRequest, QueryRequest, QueryResult, Validation
from app.models.conversations import AuditEntry
from app.models.optimization import Explanation, Optimization
from app.tools.optimization_tools import explain_query, optimize_query
from app.tools.query_tools import validate_sql

router = APIRouter(prefix="/api/agent", tags=["Agent"])


@router.post("/chat")
def chat(data: ChatRequest, owner: Owner, service: AppServices) -> AgentResponse:
    return service.agent.run(owner, data)


@router.post("/chat/stream")
def stream(data: ChatRequest, owner: Owner, service: AppServices) -> StreamingResponse:
    return StreamingResponse(service.agent.stream(owner, data), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.post("/generate")
def generate(data: ChatRequest, owner: Owner, service: AppServices) -> AgentResponse:
    mode = "developer" if data.mode == "developer" else "generate"
    return service.agent.run(owner, data.model_copy(update={"mode": mode}))


@router.post("/validate")
def validate(data: QueryRequest, owner: Owner, service: AppServices) -> Validation:
    adapter = service.connections.adapter(owner, data.connection_id)
    catalog = service.schema.get(owner, data.connection_id)
    return validate_sql(data.sql, data.parameters, catalog, adapter.dialect, adapter.spec.masked_columns)

    
@router.post("/execute")
def execute(data: QueryRequest, owner: Owner, service: AppServices) -> QueryResult:
    return service.executor.execute_read_query(owner, data)


@router.post("/explain")
def explain(data: QueryRequest, owner: Owner, service: AppServices) -> Explanation:
    return explain_query(service.executor, owner, data)


@router.post("/optimize")
def optimize(data: QueryRequest, owner: Owner, service: AppServices) -> Optimization:
    return optimize_query(service.executor, owner, data)


@router.get("/history")
def history(owner: Owner, service: AppServices) -> list[AuditEntry]:
    return service.conversations.activity(owner)
