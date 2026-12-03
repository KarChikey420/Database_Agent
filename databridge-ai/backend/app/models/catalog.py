from typing import Literal

from pydantic import BaseModel, Field

from app.utils.errors import AppError


class Column(BaseModel):
    name: str
    type: str
    nullable: bool
    description: str | None = None


class Index(BaseModel):
    name: str | None
    columns: list[str]
    unique: bool


class ForeignKey(BaseModel):
    columns: list[str]
    target_schema: str
    target_table: str
    target_columns: list[str]


class Table(BaseModel):
    schema_name: str
    name: str
    kind: Literal["table", "view"]
    columns: list[Column]
    primary_keys: list[str]
    foreign_keys: list[ForeignKey]
    indexes: list[Index]
    description: str | None = None
    definition: str | None = None

    @property
    def key(self) -> str:
        return f"{self.schema_name}.{self.name}"


class Relationship(BaseModel):
    source: str
    target: str
    source_columns: list[str]
    target_columns: list[str]
    verified: bool
    reason: str


class Catalog(BaseModel):
    version: int = 1
    fingerprint: str = ""
    databases: list[str]
    schemas: list[str]
    tables: list[Table]
    relationships: list[Relationship]
    procedures: list[dict[str, str]] = Field(default_factory=list)

    def table(self, name: str) -> Table:
        qualified = [table for table in self.tables if table.key == name]
        matches = qualified or [table for table in self.tables if table.name == name]
        if len(matches) != 1:
            raise AppError(404, "object_not_found", "Object is unavailable. Use its schema-qualified name.")
        return matches[0]


class ObjectSummary(BaseModel):
    schema_name: str
    name: str
    kind: Literal["table", "view"]


class SchemaSummary(BaseModel):
    version: int
    databases: list[str]
    schemas: list[str]
    tables: list[ObjectSummary]
    procedures: list[dict[str, str]]


class SchemaSearch(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    top_k: int | None = Field(None, ge=1, le=30)


class SchemaMatches(BaseModel):
    version: int
    tables: list[Table]
    relationships: list[Relationship]
