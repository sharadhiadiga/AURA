"""FastAPI application entrypoint for AURA."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI

from app.api import auth, checkin, history, me, recommend
from app.api.multipart_guard import CheckinBodySizeMiddleware
from app.core.config import get_config
from app.core.errors import register_exception_handlers
from app.core.security import get_env_settings
from app.db.mongo import MongoManager
from app.inference.registry import ModelRegistry


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    config = get_config()
    settings = get_env_settings()

    if getattr(app.state, "model_registry", None) is None:
        allow_stub_override: bool | None = getattr(
            app.state, "allow_stub_override", None
        )
        registry = ModelRegistry.from_settings(
            settings,
            config,
            allow_stub_override=allow_stub_override,
        )
        registry.load_all()
        app.state.model_registry = registry

    if getattr(app.state, "db", None) is not None:
        yield
        return

    manager = MongoManager()
    app.state.mongo_manager = manager
    app.state.db = await manager.connect(settings.mongo_uri, settings.mongo_db)
    try:
        yield
    finally:
        await manager.close()
        app.state.db = None


def create_app(
    db_override: Any | None = None,
    *,
    models_override: ModelRegistry | None = None,
    allow_stub: bool | None = None,
) -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="AURA API",
        version="0.1.0",
        lifespan=_lifespan,
    )
    if db_override is not None:
        app.state.db = db_override
    if models_override is not None:
        app.state.model_registry = models_override
    if allow_stub is not None:
        app.state.allow_stub_override = allow_stub
        if allow_stub and db_override is not None and models_override is None:
            registry = ModelRegistry.from_settings(
                get_env_settings(),
                get_config(),
                allow_stub_override=True,
            )
            registry.load_all()
            app.state.model_registry = registry

    register_exception_handlers(app)
    app.add_middleware(CheckinBodySizeMiddleware)

    @app.get("/health", tags=["health"])
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(auth.router, prefix="/v1")
    app.include_router(me.router, prefix="/v1")
    app.include_router(checkin.router, prefix="/v1")
    app.include_router(recommend.router, prefix="/v1")
    app.include_router(history.router, prefix="/v1")
    return app


app = create_app()
