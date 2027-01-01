"""FastAPI application entrypoint for AURA."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api import auth, checkin, me, recommend
from app.core.config import get_config
from app.core.errors import register_exception_handlers
from app.core.security import get_env_settings
from app.db.mongo import MongoManager

MAX_CHECKIN_CONTENT_LENGTH = 2 * 1024 * 1024  # 2 MB ceiling before multipart parsing


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    get_config()
    if getattr(app.state, "db", None) is not None:
        yield
        return

    settings = get_env_settings()
    manager = MongoManager()
    app.state.mongo_manager = manager
    app.state.db = await manager.connect(settings.mongo_uri, settings.mongo_db)
    try:
        yield
    finally:
        await manager.close()
        app.state.db = None


def create_app(db_override: Any | None = None) -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="AURA API",
        version="0.1.0",
        lifespan=_lifespan,
    )
    if db_override is not None:
        app.state.db = db_override

    register_exception_handlers(app)

    @app.middleware("http")
    async def limit_checkin_body_size(request: Request, call_next: Any) -> Any:
        if request.url.path == "/v1/checkin" and request.method == "POST":
            content_length = request.headers.get("content-length")
            if content_length is not None:
                try:
                    if int(content_length) > MAX_CHECKIN_CONTENT_LENGTH:
                        return JSONResponse(
                            status_code=413,
                            content={
                                "error": {
                                    "code": "payload_too_large",
                                    "message": "Check-in request body exceeds 2 MB limit",
                                }
                            },
                        )
                except ValueError:
                    pass
        return await call_next(request)

    @app.get("/health", tags=["health"])
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(auth.router, prefix="/v1")
    app.include_router(me.router, prefix="/v1")
    app.include_router(checkin.router, prefix="/v1")
    app.include_router(recommend.router, prefix="/v1")
    return app


app = create_app()
