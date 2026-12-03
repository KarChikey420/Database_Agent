from fastapi import APIRouter, Query

from app.api.deps import AppServices, Owner
from app.models.agent import QueryResult
from app.models.catalog import Catalog, ObjectSummary, Relationship, SchemaMatches, SchemaSearch, SchemaSummary, Table

router = APIRouter(prefix="/api/schema", tags=["Schema"])


def summarize(catalog: Catalog) -> SchemaSummary:
    return SchemaSummary(
        version=catalog.version, schemas=catalog.schemas, databases=catalog.databases, procedures=catalog.procedures,
        tables=[ObjectSummary(schema_name=table.schema_name, name=table.name, kind=table.kind) for table in catalog.tables],
    )


@router.get("/{connection_id}/tables")
def catalog_tables(connection_id: str, owner: Owner, service: AppServices) -> SchemaSummary:
    return summarize(service.schema.get(owner, connection_id))


@router.get("/{connection_id}/tables/{table:path}/sample")
def sample(connection_id: str, table: str, owner: Owner, service: AppServices,
           rows: int = Query(10, ge=1, le=100)) -> QueryResult:
    return service.executor.get_sample_data(owner, connection_id, table, rows)


@router.get("/{connection_id}/tables/{table:path}")
def describe_table(connection_id: str, table: str, owner: Owner, service: AppServices) -> Table:
    return service.schema.get(owner, connection_id).table(table)


@router.get("/{connection_id}/relationships")
def relationships(connection_id: str, owner: Owner, service: AppServices) -> list[Relationship]:
    return service.schema.get(owner, connection_id).relationships


@router.post("/{connection_id}/refresh")
def refresh(connection_id: str, owner: Owner, service: AppServices) -> SchemaSummary:
    return summarize(service.schema.refresh(owner, connection_id))


@router.post("/{connection_id}/search")
def search(connection_id: str, data: SchemaSearch, owner: Owner, service: AppServices) -> SchemaMatches:
    catalog = service.schema.get(owner, connection_id)
    return service.retrieve(owner, connection_id, catalog, data.question, data.top_k)
