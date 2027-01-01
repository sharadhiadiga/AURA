"""FastAPI dependency providers for config, repository, and auth."""

from __future__ import annotations

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import AuraConfig, get_config
from app.core.errors import AppError
from app.core.security import EnvSettings, decode_access_token, get_env_settings
from app.db.repositories import AuraRepository
from app.inference.registry import ModelRegistry

_bearer_scheme = HTTPBearer(auto_error=False)


def get_app_config() -> AuraConfig:
    """Return cached AuraConfig."""
    return get_config()


def get_settings() -> EnvSettings:
    """Return cached EnvSettings."""
    return get_env_settings()


def get_model_registry(request: Request) -> ModelRegistry:
    """Return the startup-initialized ModelRegistry from app.state."""
    registry = getattr(request.app.state, "model_registry", None)
    if registry is None:
        raise AppError(
            status_code=503,
            code="model_unavailable",
            message="Inference registry is not initialized",
        )
    return registry


def get_repo(request: Request) -> AuraRepository:
    """Return AuraRepository bound to app.state.db."""
    db = getattr(request.app.state, "db", None)
    if db is None:
        raise AppError(
            status_code=503,
            code="db_unavailable",
            message="Database connection is not initialized",
        )
    return AuraRepository(db)


async def get_current_user_id(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    repo: AuraRepository = Depends(get_repo),
    settings: EnvSettings = Depends(get_settings),
) -> str:
    """Authenticate Bearer JWT and verify the user still exists."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AppError(
            status_code=401,
            code="unauthorized",
            message="Missing Bearer authentication token",
        )

    user_id = decode_access_token(credentials.credentials, settings=settings)
    user = await repo.get_user(user_id)
    if user is None:
        raise AppError(
            status_code=401,
            code="unauthorized",
            message="User account does not exist",
        )
    return user_id
