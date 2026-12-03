from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.services.container import Services
from app.utils.errors import AppError

bearer = HTTPBearer(auto_error=False)


def services(request: Request) -> Services:
    return request.app.state.services


def current_user(
    service: Annotated[Services, Depends(services)],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> str:
    if not credentials:
        raise AppError(401, "invalid_session", "Sign in to continue.")
    owner = service.auth.identify(credentials.credentials)
    if not service.cache.allowed(f"user:{owner}", service.settings.rate_limit_per_minute):
        raise AppError(429, "rate_limited", "Request limit reached. Try again in a minute.")
    return owner


AppServices = Annotated[Services, Depends(services)]
Owner = Annotated[str, Depends(current_user)]
