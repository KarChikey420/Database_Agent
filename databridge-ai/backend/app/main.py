from contextlib import asynccontextmanager
import logging
import sqlite3

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ValidationError

from app.api import agent, auth, connections, conversations, exports, schema
from app.config import Settings
from app.services.container import Services
from app.utils.errors import AppError

logger = logging.getLogger("databridge")
logging.getLogger("sqlglot").setLevel(logging.ERROR)


class Health(BaseModel):
    status: str


def create_app(settings: Settings | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(application: FastAPI):
        try:
            config = settings or Settings()
        except ValidationError:
            raise RuntimeError("Invalid runtime configuration. Check .env.example and configure both keys.") from None
        service = Services(config)
        application.state.services = service
        logger.info("DataBridge startup complete")
        try:
            yield
        finally:
            service.close()

    application = FastAPI(title="DataBridge AI", version="0.1.0", lifespan=lifespan)
    cors_origins = settings.cors_origins if settings else None
    if cors_origins is None:
        try:
            cors_origins = Settings().cors_origins
        except ValidationError:
            cors_origins = ""
    application.add_middleware(
        CORSMiddleware, allow_origins=[item.strip() for item in cors_origins.split(",") if item.strip()],
        allow_methods=["GET", "POST", "DELETE"], allow_headers=["Authorization", "Content-Type"],
    )
    for router in (auth.router, connections.router, schema.router, agent.router, conversations.router, exports.router):
        application.include_router(router)

    @application.exception_handler(AppError)
    async def expected(_: Request, error: AppError) -> JSONResponse:
        return JSONResponse(
            {"error": {"code": error.code, "message": error.message}}, status_code=error.status,
            headers={"WWW-Authenticate": "Bearer"} if error.status == 401 else None,
        )

    @application.exception_handler(RequestValidationError)
    async def invalid_input(_: Request, error: RequestValidationError) -> JSONResponse:
        fields = [str(item["loc"][-1]) for item in error.errors() if item["loc"]]
        return JSONResponse({"error": {"code": "invalid_input", "message": "Check the request fields.",
                                      "fields": fields}}, status_code=422)

    @application.middleware("http")
    async def safe_errors(request: Request, call_next):
        try:
            return await call_next(request)
        except Exception as error:
            logger.error("Request failure method=%s type=%s", request.method, type(error).__name__)
            return JSONResponse({"error": {"code": "internal_error", "message": "The request could not be completed."}},
                                status_code=500)

    @application.get("/api/health")
    def health() -> Health:
        return Health(status="ok")

    @application.get("/api/ready")
    def ready(request: Request) -> Health:
        try:
            with request.app.state.services.metadata.transaction() as db:
                db.execute("SELECT 1 FROM users LIMIT 1")
        except sqlite3.Error:
            raise AppError(503, "unavailable", "Metadata storage is unavailable.") from None
        return Health(status="ready")

    return application


app = create_app()
