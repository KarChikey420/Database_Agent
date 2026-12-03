from app.agents.state import AgentState


def after_relationships(state: AgentState) -> str:
    return "response_generator" if state["mode"] == "explorer" else "query_planner"


def after_plan(state: AgentState) -> str:
    return "response_generator" if state["plan"].clarification else "sql_generator"


def next_query_step(state: AgentState, remaining: int, success: str) -> str:
    if not state.get("error"):
        return success
    if state.get("retryable") and state["retries"] < remaining:
        return "error_correction"
    return "response_generator"


def after_approval(state: AgentState) -> str:
    return "query_executor" if state["approval"] == "read_only" else "response_generator"
