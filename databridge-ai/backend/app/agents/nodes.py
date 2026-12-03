from typing import TYPE_CHECKING

from app.agents.prompts import messages, schema_payload
from app.agents.state import AgentState
from app.database.executor import QueryFailure
from app.llm.provider import Model
from app.models.agent import AgentResponse, QueryPlan, QueryRequest, SQLDraft
from app.tools.query_tools import generate_sql, generate_stored_procedure, validate_sql
from app.utils.errors import AppError

if TYPE_CHECKING:
    from app.services.container import Services


class Nodes:
    def __init__(self, services: "Services", model: Model):
        self.services = services
        self.model = model

    def intent_analyzer(self, state: AgentState) -> AgentState:
        mode = state["request"].mode
        intent = "stored_procedure" if mode == "developer" and "stored procedure" in state["request"].question.lower() else mode
        return {"mode": mode, "intent": intent, "retries": 0, "error": ""}

    def connection_resolver(self, state: AgentState) -> AgentState:
        owner = state["owner"]
        request = state["request"]
        connection_id = request.connection_id
        history: list[dict[str, str]] = []
        if request.conversation_id:
            previous, history = self.services.conversations.connection_context(owner, request.conversation_id)
            if connection_id and connection_id != previous:
                raise AppError(409, "conversation_connection_mismatch", "Use this conversation's connection.")
            connection_id = previous
        if not connection_id:
            choices = self.services.connections.list(owner)
            if len(choices) != 1:
                raise AppError(400, "connection_required", "Select a database connection.")
            connection_id = choices[0].id
        adapter = self.services.connections.adapter(owner, connection_id)
        return {"connection_id": connection_id, "adapter": adapter, "dialect": adapter.dialect, "history": history}

    def schema_retriever(self, state: AgentState) -> AgentState:
        catalog = self.services.schema.get(state["owner"], state["connection_id"])
        question = state["request"].question + " " + " ".join(turn["question"] for turn in state.get("history", [])[-2:])
        matches = self.services.retrieve(state["owner"], state["connection_id"], catalog, question)
        return {"catalog": catalog, "retrieved": matches}

    def relationship_analyzer(self, state: AgentState) -> AgentState:
        return {"relationships": [relation.model_dump() for relation in state["retrieved"].relationships]}

    def query_planner(self, state: AgentState) -> AgentState:
        plan = self.model.invoke(QueryPlan, messages(
            "Make a concise query plan. Fill the clarification field only when additional business details are necessary.",
            schema_payload(state),
        ))
        return {"plan": plan}

    def sql_generator(self, state: AgentState) -> AgentState:
        data = {**schema_payload(state), "plan": state["plan"].model_dump()}
        generate = generate_stored_procedure if state["intent"] == "stored_procedure" else generate_sql
        return {"draft": generate(self.model, data)}

    def sql_validator(self, state: AgentState) -> AgentState:
        draft = state["draft"]
        validation = validate_sql(
            draft.sql, draft.parameters, state["catalog"], state["dialect"],
            state["adapter"].spec.masked_columns, allow_script=state["mode"] == "developer",
        )
        return {"validation": validation, "error": " ".join(validation.errors), "retryable": not validation.valid}

    def security_validator(self, state: AgentState) -> AgentState:
        if state["mode"] == "read" and state["validation"].kind != "read" and not state["error"]:
            return {"error": "The agent may execute only authorized read statements.", "retryable": False}
        return {}

    def query_approval(self, state: AgentState) -> AgentState:
        return {"approval": "read_only" if state["mode"] == "read" and not state["error"] else "generation_only"}

    def query_executor(self, state: AgentState) -> AgentState:
        request = QueryRequest(connection_id=state["connection_id"], sql=state["validation"].sql,
                               parameters=state["draft"].parameters)
        try:
            return {"result": self.services.executor.execute_read_query(state["owner"], request)}
        except QueryFailure as error:
            return {"error": error.message, "retryable": error.retryable}

    def error_correction(self, state: AgentState) -> AgentState:
        draft = self.model.invoke(SQLDraft, messages(
            "Correct the SQL using the validation or database error and the known schema. Keep intent and named bindings.",
            {**schema_payload(state), "plan": state["plan"].model_dump(),
             "previous_sql": state["draft"].sql, "error": state["error"]},
        ))
        return {"draft": draft, "error": "", "retryable": False, "retries": state["retries"] + 1}

    def result_analyzer(self, state: AgentState) -> AgentState:
        result = state.get("result")
        if result is None:
            return {}
        note = f"Returned {result.row_count} rows in {result.elapsed_ms} ms."
        return {"summary": note + (" The result reached the row limit." if result.truncated else "")}

    def response_generator(self, state: AgentState) -> AgentState:
        plan = state.get("plan", QueryPlan())
        draft = state.get("draft", SQLDraft(sql=""))
        validation = state.get("validation")
        sql = validation.sql if validation and validation.valid else draft.sql
        message = state.get("error") or plan.clarification or draft.explanation
        tables = [table.key for table in state["retrieved"].tables]
        if state["mode"] == "explorer":
            message = f"Found {len(tables)} schema objects related to your question."
        message = " ".join(text for text in (message, state.get("summary", "")) if text)
        return {"response": AgentResponse(
            message=message or "SQL generated for review.", mode=state["mode"], dialect=state["dialect"],
            sql=sql, parameters=draft.parameters, assumptions=plan.assumptions, validation=validation,
            result=state.get("result"), tables=tables, retries=state["retries"], connection_id=state["connection_id"],
        )}
