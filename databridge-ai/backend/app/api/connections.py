from fastapi import APIRouter, Response

from app.api.deps import AppServices, Owner
from app.models.connections import ConnectionInfo, ConnectionSpec, ConnectionTest

router = APIRouter(prefix="/api/connections", tags=["Connections"])


@router.post("/test")
def test_connection(data: ConnectionSpec, owner: Owner, service: AppServices) -> ConnectionTest:
    return ConnectionTest(connected=True, dialect=service.connections.test(data))


@router.post("", status_code=201)
def create_connection(data: ConnectionSpec, owner: Owner, service: AppServices) -> ConnectionInfo:
    return service.connections.create(owner, data)


@router.get("")
def list_connections(owner: Owner, service: AppServices) -> list[ConnectionInfo]:
    return service.connections.list(owner)


@router.get("/{connection_id}")
def get_connection(connection_id: str, owner: Owner, service: AppServices) -> ConnectionInfo:
    return service.connections.get(owner, connection_id)


@router.delete("/{connection_id}", status_code=204)
def delete_connection(connection_id: str, owner: Owner, service: AppServices) -> Response:
    service.delete_connection(owner, connection_id)
    return Response(status_code=204)
