from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from app.api.deps import AppServices, Owner
from app.utils.errors import AppError

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


class Login(BaseModel):
    username: str = Field(min_length=1, max_length=128)
    password: str = Field(min_length=1, max_length=256)


class Session(BaseModel):
    access_token: str
    token_type: str = "bearer"


class Identity(BaseModel):
    id: str


@router.post("/login")
def login(data: Login, service: AppServices, request: Request) -> Session:
    address = request.client.host if request.client else "unknown"
    if not service.cache.allowed(f"login:{address}", 15):
        raise AppError(429, "rate_limited", "Wait a minute before signing in again.")
    return Session(access_token=service.auth.login(data.username, data.password))


@router.get("/me")
def me(owner: Owner) -> Identity:
    return Identity(id=owner)
