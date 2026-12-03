from app.llm.provider import Model
from app.models.agent import SQLDraft
from app.agents.prompts import messages
from app.security.sql import validate_sql as validate_sql

__all__ = ["generate_sql", "generate_stored_procedure", "validate_sql"]


def generate_sql(model: Model, data: dict) -> SQLDraft:
    return model.invoke(SQLDraft, messages(
        "Generate SQL using the discovered identifiers and dialect. Omit SELECT * where possible. "
        "Use named :parameters for supplied values. Return an explanation and the matching named parameter bindings.",
        data,
    ))


def generate_stored_procedure(model: Model, data: dict) -> SQLDraft:
    return model.invoke(SQLDraft, messages(
        "Generate a stored procedure installation script for the given dialect and schema, as a draft. "
        "Do not propose privileged server or filesystem operations. Explain when the dialect lacks stored procedures.",
        data,
    ))
