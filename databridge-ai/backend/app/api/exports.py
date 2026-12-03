from typing import Literal

from fastapi import APIRouter, Response

from app.api.deps import AppServices, Owner
from app.models.agent import QueryResult
from app.tools.export_tools import export_results

router = APIRouter(prefix="/api/export", tags=["Export"])


@router.post("/{file_type}")
def export(file_type: Literal["csv", "excel"], data: QueryResult, owner: Owner, service: AppServices) -> Response:
    contents, mime, filename = export_results(data, file_type, service.settings.max_query_rows)
    return Response(contents, media_type=mime, headers={"Content-Disposition": f'attachment; filename="{filename}"'})
