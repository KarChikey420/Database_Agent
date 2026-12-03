from pydantic import BaseModel

from app.models.agent import QueryResult


class Explanation(BaseModel):
    dialect: str
    plan: QueryResult
    notes: list[str]


class Optimization(BaseModel):
    original_query: str
    optimized_query: str | None
    explanation: list[str]
    index_recommendations: list[str]
    trade_offs: list[str]
