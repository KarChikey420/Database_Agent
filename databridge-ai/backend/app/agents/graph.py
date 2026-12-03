from collections.abc import Iterator
import json
import logging
from typing import TYPE_CHECKING

from langgraph.graph import END, START, StateGraph

from app.agents.nodes import Nodes
from app.agents.router import after_approval, after_plan, after_relationships, next_query_step
from app.agents.state import AgentState
from app.llm.provider import Model
from app.models.agent import AgentResponse, ChatRequest
from app.utils.errors import AppError

if TYPE_CHECKING:
    from app.services.container import Services

logger = logging.getLogger("databridge.agent")

NODES = (
    "intent_analyzer", "connection_resolver", "schema_retriever", "relationship_analyzer",
    "query_planner", "sql_generator", "sql_validator", "security_validator", "query_approval",
    "query_executor", "error_correction", "result_analyzer", "response_generator",
)


class AgentWorkflow:
    def __init__(self, services: "Services", model: Model):
        self.nodes = Nodes(services, model)
        self.services = services
        graph = StateGraph(AgentState)
        for name in NODES:
            graph.add_node(name, getattr(self.nodes, name))
        for source, target in (
            (START, "intent_analyzer"), ("intent_analyzer", "connection_resolver"),
            ("connection_resolver", "schema_retriever"), ("schema_retriever", "relationship_analyzer"),
            ("sql_generator", "sql_validator"), ("sql_validator", "security_validator"),
            ("error_correction", "sql_validator"), ("result_analyzer", "response_generator"),
            ("response_generator", END),
        ):
            graph.add_edge(source, target)
        graph.add_conditional_edges("relationship_analyzer", after_relationships, ["response_generator", "query_planner"])
        graph.add_conditional_edges("query_planner", after_plan, ["response_generator", "sql_generator"])
        graph.add_conditional_edges("security_validator", self.after_validation,
                                    ["query_approval", "error_correction", "response_generator"])
        graph.add_conditional_edges("query_approval", after_approval, ["query_executor", "response_generator"])
        graph.add_conditional_edges("query_executor", self.after_execution,
                                    ["result_analyzer", "error_correction", "response_generator"])
        self.graph = graph.compile()

    def after_validation(self, state: AgentState) -> str:
        return next_query_step(state, self.services.settings.max_agent_retries, "query_approval")

    def after_execution(self, state: AgentState) -> str:
        return next_query_step(state, self.services.settings.max_agent_retries, "result_analyzer")

    def run(self, owner: str, request: ChatRequest) -> AgentResponse:
        result = self.graph.invoke({"owner": owner, "request": request}, {"recursion_limit": 48})["response"]
        return self.finish(owner, request, result)

    def finish(self, owner: str, request: ChatRequest, result: AgentResponse) -> AgentResponse:
        return self.services.conversations.append(owner, result.connection_id or "", request.conversation_id,
                                                  request.question, result)

    def stream(self, owner: str, request: ChatRequest) -> Iterator[str]:
        try:
            for update in self.graph.stream({"owner": owner, "request": request}, {"recursion_limit": 48},
                                            stream_mode="updates"):
                for node, output in update.items():
                    if node == "response_generator":
                        result = self.finish(owner, request, output['response'])
                        yield f"event: result\ndata: {result.model_dump_json()}\n\n"
                    else:
                        yield f"event: progress\ndata: {json.dumps({'node': node})}\n\n"
        except AppError as error:
            yield f"event: error\ndata: {json.dumps({'code': error.code, 'message': error.message})}\n\n"
        except Exception as error:
            logger.error("Agent stream failed type=%s", type(error).__name__)
            payload = json.dumps({"code": "agent_failed", "message": "The agent could not complete the request."})
            yield f"event: error\ndata: {payload}\n\n"
